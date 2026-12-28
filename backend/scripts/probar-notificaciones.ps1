<#
.SYNOPSIS
  Prueba de extremo a extremo de Notificaciones (iteración 2, paso 3).

.DESCRIPTION
  Parte A - Avisos, reintentos y duplicados (siempre):
    Crea dos empresas, registra teléfonos simulados, lleva una orden hasta
    COMPLETED y comprueba que cada empresa recibe 4 avisos, que un push que
    falla se reintenta a 1 s y 10 s, y que un evento repetido no crea avisos.

  Parte B - Caída del servicio (con -Resiliencia):
    Detiene Notificaciones, crea y acepta otra orden, y comprueba que al volver
    llegan todos los avisos, sin pérdidas ni repetidos (prueba V8).

  Parte C - Cola .dlq (con -Dlq, tarda cerca de 90 s):
    Un push agota los reintentos (1, 10 y 60 s), el evento termina en la .dlq
    y después se reenvía con éxito desde ahí.

  Los teléfonos son simulados: no necesita credenciales de Firebase. Si ya
  configuraste secrets/firebase/service-account.json, FCM los rechazará.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\scripts\probar-notificaciones.ps1
  powershell -ExecutionPolicy Bypass -File .\scripts\probar-notificaciones.ps1 -Resiliencia -Dlq
#>
param(
    [string] $Gateway = "http://localhost:8000",
    [string] $RabbitUi = "http://localhost:15672",
    [switch] $Resiliencia,
    [switch] $Dlq
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$queue = "nexus.notificaciones.eventos"

$envFile = Join-Path $root ".env"
if (-not (Test-Path $envFile)) { throw "No existe $envFile" }
$cfg = @{}
Get-Content $envFile | Where-Object { $_ -match '^\s*[A-Z_]+=' } | ForEach-Object {
    $k, $v = $_ -split '=', 2; $cfg[$k.Trim()] = $v.Trim()
}
$rabbitHeaders = @{ Authorization = "Basic " + [Convert]::ToBase64String(
        [Text.Encoding]::ASCII.GetBytes("$($cfg.RABBITMQ_DEFAULT_USER):$($cfg.RABBITMQ_DEFAULT_PASS)")) }

function Step($text) { Write-Host "`n>> $text" -ForegroundColor Cyan }
function Ok($text)   { Write-Host "   OK  $text" -ForegroundColor Green }
function Info($text) { Write-Host "       $text" -ForegroundColor Gray }
function Check($condition, $text) {
    if (-not $condition) { throw "FALLO: $text" }
    Ok $text
}

function Api($Method, $Path, $Body = $null, $Token = $null) {
    $headers = @{}
    if ($Token) { $headers.Authorization = "Bearer $Token" }
    $params = @{ Method = $Method; Uri = "$Gateway$Path"; Headers = $headers }
    if ($Body) { $params.ContentType = "application/json"; $params.Body = ($Body | ConvertTo-Json -Depth 5) }
    try { return Invoke-RestMethod @params }
    catch {
        $detail = $_.Exception.Message
        try { $detail = (New-Object IO.StreamReader($_.Exception.Response.GetResponseStream())).ReadToEnd() } catch {}
        throw "$Method $Path falló: $detail"
    }
}

# Repite la comprobación hasta que se cumpla o se acabe el tiempo.
function Wait-Until($Seconds, [scriptblock] $Condition) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    do {
        if (& $Condition) { return $true }
        Start-Sleep -Seconds 1
    } while ((Get-Date) -lt $deadline)
    return $false
}

function Rabbit-Post($Path, $Body) {
    $json = [Text.Encoding]::UTF8.GetBytes(($Body | ConvertTo-Json -Depth 5))
    return Invoke-RestMethod -Method Post -Uri "$RabbitUi/api/$Path" -Headers $rabbitHeaders `
        -ContentType "application/json" -Body $json
}

function Queue-Count($name) {
    $lines = docker exec nexus-rabbitmq rabbitmqctl list_queues name messages --quiet --no-table-headers
    foreach ($line in $lines) {
        $parts = "$line".Trim() -split '\s+'
        if ($parts[0] -eq $name) { return [int]$parts[1] }
    }
    return 0
}

function Notices($org, $orderId) {
    $page = Api GET "/api/notifications/notifications?limit=100" $null $org.token
    return @($page.notifications | Where-Object { $_.entity_id -eq $orderId } | Sort-Object version)
}

function Push-Count($notices, $state) {
    $total = 0
    foreach ($n in $notices) { if ($n.push.$state) { $total += $n.push.$state } }
    return $total
}

function Add-Phone($org, $phoneToken) {
    Api POST "/api/notifications/devices" @{ token = $phoneToken; platform = "android" } $org.token | Out-Null
}

function New-Order($rental, $wash) {
    $vehicle = Api POST "/api/vehicles/vehicles" @{
        plate = "PB" + (Get-Random -Minimum 1000 -Maximum 9999)
        brand = "Toyota"; model = "Corolla"; year = 2022; branch = "Quito Norte"
    } $rental.token
    return Api POST "/api/services/requests" @{
        vehicle_id = $vehicle.id; provider_org_id = $wash.org; type = "WASH"; notes = "Prueba de avisos"
    } $rental.token
}

function Move-Order($order, $org, $state) {
    Api POST "/api/services/requests/$($order.id)/transition" @{ to_status = $state } $org.token | Out-Null
}

function Show-Notices($title, $notices) {
    Write-Host "`n   $title" -ForegroundColor Yellow
    $notices | Format-Table @{l = "Versión"; e = { $_.version } }, @{l = "Aviso"; e = { $_.title } },
        @{l = "Push"; e = { ($_.push.PSObject.Properties | ForEach-Object { "$($_.Name)=$($_.Value)" }) -join ", " } } -AutoSize |
        Out-String -Width 120 | Write-Host
}

# --- Preparación ----------------------------------------------------------------
Step "Comprobando que el backend responde"
$health = Api GET "/api/health"
Check ($health.services.'notifications-service'.status -eq "up") "notifications-service arriba"

$suffix = Get-Date -Format "MMddHHmmss"
$password = "Demo$($suffix)x"
Step "Creando organizaciones y teléfonos de prueba ($suffix)"
$orgs = @{}
foreach ($o in @(
        @{ key = "rental"; name = "RentCar Ecuador $suffix"; type = "RENTAL" },
        @{ key = "wash"; name = "Lavado Express $suffix"; type = "WASH_CENTER" })) {
    $email = "$($o.key)-ntf-$suffix@demo.nexus.ec"
    $reg = Api POST "/api/users/auth/register-organization" @{
        organization_name = $o.name; organization_type = $o.type
        full_name = "Admin $($o.key)"; email = $email; password = $password
    }
    $login = Api POST "/api/users/auth/login" @{ email = $email; password = $password }
    $orgs[$o.key] = @{ org = $reg.organization.id; token = $login.access_token }
}
$rental = $orgs.rental; $wash = $orgs.wash
Api POST "/api/users/organization-links" @{ provider_org_id = $wash.org } $rental.token | Out-Null
Add-Phone $rental "demo-ok-$suffix"
Add-Phone $rental "demo-falla-2-$suffix"
Add-Phone $rental "demo-baja-$suffix"
Add-Phone $wash "demo-ok-lavado-$suffix"
Ok "RentCar tiene 3 teléfonos (uno falla 2 veces, otro desinstaló la app) y Lavado tiene 1"

# --- Parte A --------------------------------------------------------------------
Step "PARTE A - Avisos de una orden completa"
$order = New-Order $rental $wash
foreach ($state in "ACCEPTED", "IN_PROGRESS", "COMPLETED") { Move-Order $order $wash $state }
Info "Orden completada. Esperando los avisos y los reintentos (unos 15 s)..."
$done = Wait-Until 40 {
    $r = Notices $rental $order.id
    $w = Notices $wash $order.id
    ($r.Count -eq 4) -and ($w.Count -eq 4) -and ((Push-Count $r "SIMULATED") -eq 6) -and ((Push-Count $w "SIMULATED") -eq 1)
}
$r = Notices $rental $order.id; $w = Notices $wash $order.id
Show-Notices "Avisos de RentCar (solicitante)" $r
Show-Notices "Avisos de Lavado (proveedor)" $w
Check $done "Cada empresa recibió sus 4 avisos y el teléfono que fallaba los recibió tras los reintentos"
$phones = @(Api GET "/api/notifications/devices" $null $rental.token | ForEach-Object { $_ })
Check ($phones.Count -eq 2) "El teléfono sin la app se dio de baja solo (quedan $($phones.Count))"

Step "Repitiendo a propósito un evento ya procesado"
$sql = "SELECT payload FROM outbox_events WHERE aggregate_id = '$($order.id)' ORDER BY aggregate_version LIMIT 1"
$payload = (docker exec nexus-postgres psql -U $cfg.POSTGRES_USER -d services_db -tAc $sql) -join ""
if (-not $payload) { throw "No se encontró el evento original en services_db" }
foreach ($i in 1..3) {
    Rabbit-Post "exchanges/%2F/amq.default/publish" @{
        routing_key = $queue; payload = $payload; payload_encoding = "string"; properties = @{}
    } | Out-Null
}
Start-Sleep -Seconds 3
Check ((Notices $rental $order.id).Count -eq 4 -and (Notices $wash $order.id).Count -eq 4) "El evento llegó 3 veces más y no se repitió ningún aviso"

# --- Parte B --------------------------------------------------------------------
if ($Resiliencia) {
    Step "PARTE B - Notificaciones caído"
    docker stop nexus-notifications-service | Out-Null
    Ok "notifications-service detenido"
    try {
        $orderB = New-Order $rental $wash
        Move-Order $orderB $wash "ACCEPTED"
        Ok "La orden se creó y se aceptó igual"
        Check (Wait-Until 20 { (Queue-Count $queue) -ge 2 }) "Los 2 eventos esperan en RabbitMQ"
    } finally {
        docker start nexus-notifications-service | Out-Null
    }
    Info "Servicio arrancando de nuevo..."
    $back = Wait-Until 90 {
        try { (Notices $rental $orderB.id).Count -ge 2 -and (Notices $wash $orderB.id).Count -ge 2 } catch { $false }
    }
    Start-Sleep -Seconds 3
    $exact = (Notices $rental $orderB.id).Count -eq 2 -and (Notices $wash $orderB.id).Count -eq 2
    Check ($back -and $exact) "Al volver llegaron todos los avisos, sin pérdidas ni repetidos"
}

# --- Parte C --------------------------------------------------------------------
if ($Dlq) {
    Step "PARTE C - Reintentos agotados y cola .dlq"
    $before = Queue-Count "$queue.dlq"
    Add-Phone $wash "demo-falla-4-$suffix"
    $orderC = New-Order $rental $wash
    Info "Un teléfono de Lavado falla siempre. Reintentos a 1, 10 y 60 s (unos 75 s)..."
    Check (Wait-Until 110 { (Queue-Count "$queue.dlq") -gt $before }) "El evento terminó en la .dlq tras 4 intentos"
    Check ((Push-Count (Notices $wash $orderC.id) "FAILED") -eq 1) "Ese push quedó como FAILED y el del otro teléfono sí llegó"
    Info (docker exec nexus-notifications-service python -m app.events.redrive)
    Check (Wait-Until 20 { (Push-Count (Notices $wash $orderC.id) "SIMULATED") -eq 2 }) "Reenviado desde la .dlq: el push pendiente llegó"
}

Write-Host "`nPrueba de Notificaciones superada." -ForegroundColor Green
if (-not ($Resiliencia -and $Dlq)) { Write-Host "Agrega -Resiliencia y -Dlq para las pruebas de caída y de la .dlq." }
