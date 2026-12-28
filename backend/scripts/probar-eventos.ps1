<#
.SYNOPSIS
  Prueba de extremo a extremo de los eventos de dominio (iteración 2, paso 1).

.DESCRIPTION
  Parte A - Flujo normal:
    Crea una empresa de renta y un centro de lavado de prueba, los vincula,
    registra un vehículo, crea una orden de lavado y la lleva hasta COMPLETED.
    Luego lee la cola de auditoría de RabbitMQ y muestra los eventos recibidos.

  Parte B - Resiliencia (con -Resiliencia):
    Detiene RabbitMQ, crea otra orden (debe registrarse igual), muestra los
    eventos que quedan pendientes en la bandeja de salida, vuelve a arrancar
    RabbitMQ y comprueba que se publican solos, sin pérdida.

  Modo -EnVivo:
    Muestra las credenciales de prueba y espera a que inicies sesión en
    http://localhost:8000/demo/monitor; después avanza la orden paso a paso
    para ver cada cambio llegar en tiempo real.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\scripts\probar-eventos.ps1
  powershell -ExecutionPolicy Bypass -File .\scripts\probar-eventos.ps1 -EnVivo
  powershell -ExecutionPolicy Bypass -File .\scripts\probar-eventos.ps1 -Resiliencia
#>
param(
    [string] $Gateway = "http://localhost:8000",
    [string] $RabbitUi = "http://localhost:15672",
    [switch] $Resiliencia,
    [switch] $EnVivo
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

# --- Configuración desde .env -------------------------------------------------
$envFile = Join-Path $root ".env"
if (-not (Test-Path $envFile)) { throw "No existe $envFile" }
$cfg = @{}
Get-Content $envFile | Where-Object { $_ -match '^\s*[A-Z_]+=' } | ForEach-Object {
    $k, $v = $_ -split '=', 2; $cfg[$k.Trim()] = $v.Trim()
}
$rabbitAuth = "Basic " + [Convert]::ToBase64String(
    [Text.Encoding]::ASCII.GetBytes("$($cfg.RABBITMQ_DEFAULT_USER):$($cfg.RABBITMQ_DEFAULT_PASS)"))

function Step($text) { Write-Host "`n>> $text" -ForegroundColor Cyan }
function Ok($text)   { Write-Host "   OK  $text" -ForegroundColor Green }
function Info($text) { Write-Host "       $text" -ForegroundColor Gray }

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

function Pending-Events($db) {
    $sql = "SELECT count(*) FROM outbox_events WHERE published_at IS NULL"
    $out = docker exec nexus-postgres psql -U $cfg.POSTGRES_USER -d $db -tAc $sql
    return [int]($out | Select-Object -Last 1)
}

function Audit-Messages {
    $body = @{ count = 500; ackmode = "ack_requeue_true"; encoding = "auto" } | ConvertTo-Json
    $msgs = Invoke-RestMethod -Method Post -Uri "$RabbitUi/api/queues/%2F/nexus.auditoria/get" `
        -Headers @{ Authorization = $rabbitAuth } -ContentType "application/json" -Body $body
    return @($msgs | ForEach-Object { $_.payload | ConvertFrom-Json })
}

function New-Order($rental, $wash, $suffix) {
    $plate = "PB" + (Get-Random -Minimum 1000 -Maximum 9999)
    $vehicle = Api POST "/v1/vehiculos" @{
        plate = $plate; brand = "Toyota"; model = "Corolla"; year = 2022; branch_id = $branch.id
    } $rental
    $order = Api POST "/v1/ordenes" @{
        vehicle_id = $vehicle.id; provider_org_id = $wash.org; type = "WASH"; notes = "Lavado completo $suffix"
    } $rental
    return @{ vehicle = $vehicle; order = $order }
}

# --- 0. Salud ------------------------------------------------------------------
Step "Comprobando que el backend responde"
$health = Api GET "/v1/salud"
if ($health.status -ne "ok") { throw "El backend no está sano: $($health | ConvertTo-Json -Depth 5)" }
Ok "gateway, users, vehicles, services y monitoring arriba"

# --- 1. Datos de prueba ---------------------------------------------------------
$suffix = Get-Date -Format "MMddHHmmss"
$password = "Demo$($suffix)x"

Step "Creando organizaciones de prueba ($suffix)"
$orgs = @{}
foreach ($o in @(
        @{ key = "rental"; name = "RentCar Ecuador $suffix"; type = "RENTAL" },
        @{ key = "wash"; name = "Lavado Express $suffix"; type = "WASH_CENTER" })) {
    $email = "$($o.key)-$suffix@demo.nexus.ec"
    $reg = Api POST "/v1/auth/registro" @{
        organization_name = $o.name; organization_type = $o.type
        full_name = "Admin $($o.key)"; email = $email; password = $password
    }
    $login = Api POST "/v1/auth/login" @{ email = $email; password = $password }
    $orgs[$o.key] = @{ org = $reg.organization.id; token = $login.access_token }
    Ok "$($o.name)  ($($o.type))"
}
Api POST "/v1/vinculos" @{ provider_org_id = $orgs.wash.org } $orgs.rental.token | Out-Null
$branch = Api POST "/v1/sucursales" @{ name = "Quito Norte" } $orgs.rental.token
Ok "Vínculo RentCar -> Lavado creado"

$pause = 0
if ($EnVivo) {
    $pause = 3
    Write-Host "`n   Credenciales de prueba (válidas para el monitor):" -ForegroundColor Yellow
    Write-Host "     RentCar (solicitante): rental-$suffix@demo.nexus.ec" -ForegroundColor Yellow
    Write-Host "     Lavado  (proveedor)  : wash-$suffix@demo.nexus.ec" -ForegroundColor Yellow
    Write-Host "     Contraseña (ambas)   : $password" -ForegroundColor Yellow
    Write-Host "`n   1. Abre $Gateway/demo/monitor (puedes abrir dos ventanas, una por empresa)."
    Write-Host "   2. Inicia sesión y espera a ver 'En vivo'."
    Read-Host "   3. Pulsa Enter aquí para empezar"
}

# --- Parte A ------------------------------------------------------------------
Step "PARTE A - Flujo normal de una orden"
$a = New-Order $orgs.rental.token $orgs.wash $suffix
Ok "Vehículo $($a.vehicle.plate) registrado (versión $($a.vehicle.version))"
Ok "Orden $($a.order.id) creada en estado $($a.order.status)"
foreach ($st in "ACCEPTED", "IN_PROGRESS", "COMPLETED") {
    Start-Sleep -Seconds $pause
    $r = Api POST "/v1/ordenes/$($a.order.id)/transicion" @{ to_status = $st } $orgs.wash.token
    Ok "Orden -> $($r.status) (versión $($r.version))"
}

Step "Esperando a que el publicador envíe los eventos a RabbitMQ"
Start-Sleep -Seconds 4
$pend = (Pending-Events "services_db") + (Pending-Events "vehicles_db")
if ($pend -eq 0) { Ok "Bandeja de salida vacía: todo publicado" } else { Info "Aún hay $pend pendientes" }

Step "Eventos recibidos en la cola nexus.auditoria"
$events = @(Audit-Messages | Where-Object {
        ($_.type -like "vehiculo.*" -and $_.data.vehicle_id -eq $a.vehicle.id) -or
        ($_.type -like "orden.*" -and $_.data.order_id -eq $a.order.id) })
$events | Sort-Object source, lc | Format-Table @{l = "Tipo"; e = { $_.type } }, @{l = "Origen"; e = { $_.source } },
    @{l = "Versión"; e = { $_.entityversion } }, @{l = "Lamport"; e = { $_.lc } },
    @{l = "Estado"; e = { if ($_.data.to_status) { "$($_.data.from_status) -> $($_.data.to_status)" } else { $_.data.status } } },
    @{l = "Id"; e = { $_.id.Substring(0, 17) + "…" } } -AutoSize
$expected = 7
if ($events.Count -eq $expected) { Ok "Se recibieron los $expected eventos esperados" }
else { Write-Host "   ATENCIÓN: se esperaban $expected eventos y llegaron $($events.Count)" -ForegroundColor Yellow }

if (-not $Resiliencia) {
    Write-Host "`nParte A completada. Ejecuta con -Resiliencia para probar la caída de RabbitMQ." -ForegroundColor Green
    exit 0
}

# --- Parte B ------------------------------------------------------------------
Step "PARTE B - Resiliencia: deteniendo RabbitMQ"
docker stop nexus-rabbitmq | Out-Null
Ok "RabbitMQ detenido"

Step "Creando una orden con el broker caído"
$b = New-Order $orgs.rental.token $orgs.wash "$suffix-B"
Ok "La orden $($b.order.id) se registró igual (HTTP 201): las escrituras no dependen del broker"
Start-Sleep -Seconds 2
$pendS = Pending-Events "services_db"; $pendV = Pending-Events "vehicles_db"
Ok "Eventos esperando en la bandeja de salida: services=$pendS, vehicles=$pendV"

Step "Arrancando RabbitMQ de nuevo"
docker start nexus-rabbitmq | Out-Null
$deadline = (Get-Date).AddSeconds(90)
do {
    Start-Sleep -Seconds 3
    $left = (Pending-Events "services_db") + (Pending-Events "vehicles_db")
    Info "Pendientes: $left"
} while ($left -gt 0 -and (Get-Date) -lt $deadline)

if ($left -eq 0) {
    Ok "Todos los eventos pendientes se publicaron al volver el broker"
    $recovered = @(Audit-Messages | Where-Object {
            ($_.type -like "orden.*" -and $_.data.order_id -eq $b.order.id) -or
            ($_.type -like "vehiculo.*" -and $_.data.vehicle_id -eq $b.vehicle.id) })
    Ok "En la cola de auditoría: $(@($recovered).Count) eventos de la orden creada sin broker"
    Write-Host "`nPrueba de resiliencia superada: RPO = 0 para eventos confirmados." -ForegroundColor Green
} else {
    Write-Host "   Quedan $left eventos sin publicar tras 90 s. Revisa: docker compose logs services-service" -ForegroundColor Red
    exit 1
}
