<#
.SYNOPSIS
  Prueba de extremo a extremo de Incidentes.

.DESCRIPTION
  Parte A (siempre):
    El lavadero reporta un daño en el vehículo de una orden, sube una foto
    directo a MinIO, la dueña lo deriva a un taller, el taller lo diagnostica y
    lo repara, y la dueña lo cierra. Mientras tanto el vehículo queda bloqueado.
    Comprueba además que un reporte reintentado no se duplica, que MinIO rechaza
    un archivo alterado, que una foto repetida no se sube dos veces, y que los
    cambios llegan a Notificaciones y a Monitoreo.

  Parte B (con -Resiliencia):
    Detiene MinIO y RabbitMQ, comprueba que se puede seguir reportando, y que al
    volver se completan la foto y los avisos.

  Modo -EnVivo:
    Muestra las credenciales y espera a que abras el monitor; después avanza el
    incidente paso a paso para verlo en tiempo real.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\scripts\probar-incidentes.ps1 -Resiliencia
  powershell -ExecutionPolicy Bypass -File .\scripts\probar-incidentes.ps1 -EnVivo
#>
param(
    [string] $Gateway = "http://localhost:8000",
    [switch] $Resiliencia,
    [switch] $EnVivo
)

$ErrorActionPreference = "Stop"

function Step($text) { Write-Host "`n>> $text" -ForegroundColor Cyan }
function Ok($text)   { Write-Host "   OK  $text" -ForegroundColor Green }
function Info($text) { Write-Host "       $text" -ForegroundColor Gray }
function Check($condition, $text) {
    if (-not $condition) { throw "FALLO: $text" }
    Ok $text
}

function Api($Method, $Path, $Body = $null, $Token = $null, $Extra = @{}) {
    $headers = @{} + $Extra
    if ($Token) { $headers.Authorization = "Bearer $Token" }
    $params = @{ Method = $Method; Uri = "$Gateway$Path"; Headers = $headers }
    if ($Body) { $params.ContentType = "application/json"; $params.Body = [Text.Encoding]::UTF8.GetBytes(($Body | ConvertTo-Json -Depth 5)) }
    try {
        # Windows PowerShell 5.1 no lee como UTF-8 las respuestas JSON: se decodifican aquí.
        $response = Invoke-WebRequest -UseBasicParsing @params
        return [Text.Encoding]::UTF8.GetString($response.RawContentStream.ToArray()) | ConvertFrom-Json
    }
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

# Código HTTP de una llamada que se espera que falle.
function Status-Of([scriptblock] $Call) {
    try { & $Call | Out-Null; return 200 }
    catch { return [int]$_.Exception.Response.StatusCode }
}

# Una imagen PNG válida de 1x1; los bytes al final la hacen distinta cada vez.
function New-Photo {
    $png = [Convert]::FromBase64String("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
    return [byte[]]($png + [Guid]::NewGuid().ToByteArray())
}

function Sha256($bytes) {
    $hash = [Security.Cryptography.SHA256]::Create().ComputeHash([byte[]]$bytes)
    return ([BitConverter]::ToString($hash) -replace "-", "").ToLower()
}

function Announce($incident, $photo, $org) {
    return Api POST "/api/incidents/incidents/$($incident.id)/evidences" @{
        sha256 = (Sha256 $photo); filename = "puerta.png"; content_type = "image/png"; size_bytes = $photo.Length
    } $org.token
}

function Send-File($upload, $bytes) {
    $checksum = @{ "x-amz-checksum-sha256" = $upload.headers.'x-amz-checksum-sha256' }
    Invoke-WebRequest -UseBasicParsing -Method Put -Uri $upload.url -Headers $checksum `
        -ContentType $upload.headers.'Content-Type' -Body ([byte[]]$bytes) | Out-Null
}

function Confirm-Evidence($incident, $evidence, $org) {
    return Api POST "/api/incidents/incidents/$($incident.id)/evidences/$($evidence.id)/confirm" $null $org.token
}

function Move-Incident($incident, $org, $state) {
    Start-Sleep -Seconds $pause
    $r = Api POST "/api/incidents/incidents/$($incident.id)/transition" @{ to_status = $state } $org.token
    Ok "Incidente -> $($r.status) (versión $($r.version))"
}

# Con un solo aviso devuelve un objeto suelto, que en Windows PowerShell 5.1 no tiene
# Count: al contar, envuelve siempre la llamada en @(...).
function Notices($org, $incidentId) {
    $page = Api GET "/api/notifications/notifications?limit=100" $null $org.token
    return @($page.notifications | Where-Object { $_.entity_id -eq $incidentId } | Sort-Object version)
}

function Projection($org, $incidentId) {
    $snapshot = Api GET "/api/monitoring/snapshot" $null $org.token
    return $snapshot.incidents | Where-Object { $_.incident_id -eq $incidentId }
}

function Vehicle-Becomes($state) {
    return Wait-Until 30 { (Api GET "/api/vehicles/vehicles/$($vehicle.id)" $null $rental.token).status -eq $state }
}

# --- Preparación ----------------------------------------------------------------
Step "Comprobando que el backend responde"
$health = Api GET "/api/health"
Check ($health.services.'incidents-service'.status -eq "up") "incidents-service arriba"

$suffix = Get-Date -Format "MMddHHmmss"
$password = "Demo$($suffix)x"
Step "Creando organizaciones, vehículo y orden de prueba ($suffix)"
$orgs = @{}
foreach ($o in @(
        @{ key = "rental"; name = "RentCar Ecuador $suffix"; type = "RENTAL" },
        @{ key = "wash"; name = "Lavado Express $suffix"; type = "WASH_CENTER" },
        @{ key = "shop"; name = "Taller Mecánico $suffix"; type = "WORKSHOP" },
        @{ key = "other"; name = "Empresa Ajena $suffix"; type = "WASH_CENTER" })) {
    $email = "$($o.key)-inc-$suffix@demo.nexus.ec"
    $reg = Api POST "/api/users/auth/register-organization" @{
        organization_name = $o.name; organization_type = $o.type
        full_name = "Admin $($o.key)"; email = $email; password = $password
    }
    $login = Api POST "/api/users/auth/login" @{ email = $email; password = $password }
    $orgs[$o.key] = @{ org = $reg.organization.id; token = $login.access_token; email = $email }
}
$rental = $orgs.rental; $wash = $orgs.wash; $shop = $orgs.shop; $other = $orgs.other
foreach ($provider in @($wash, $shop)) {
    Api POST "/api/users/organization-links" @{ provider_org_id = $provider.org } $rental.token | Out-Null
}
$vehicle = Api POST "/api/vehicles/vehicles" @{
    plate = "PB" + (Get-Random -Minimum 1000 -Maximum 9999)
    brand = "Toyota"; model = "Corolla"; year = 2022; branch = "Quito Norte"
} $rental.token
$order = Api POST "/api/services/requests" @{
    vehicle_id = $vehicle.id; provider_org_id = $wash.org; type = "WASH"; notes = "Prueba de incidentes"
} $rental.token
Ok "Vehículo $($vehicle.plate) con una orden de lavado"

$pause = 0
if ($EnVivo) {
    $pause = 3
    Write-Host "`n   1. Abre $Gateway/demo/monitor (puedes abrir varias ventanas, una por empresa)." -ForegroundColor Yellow
    Write-Host "        RentCar    : $($rental.email)" -ForegroundColor Yellow
    Write-Host "        Lavado     : $($wash.email)" -ForegroundColor Yellow
    Write-Host "        Taller     : $($shop.email)" -ForegroundColor Yellow
    Write-Host "        Contraseña : $password" -ForegroundColor Yellow
    Read-Host "   2. Cuando diga 'En vivo', pulsa Enter aquí para empezar"
}

$report = @{
    vehicle_id = $vehicle.id; order_id = $order.id; type = "DAMAGE"; severity = "HIGH"
    title = "Rayón en la puerta"; description = "Se detectó al recibir el vehículo"
}

# --- Parte A --------------------------------------------------------------------
Step "PARTE A - El lavadero reporta un daño, con reintentos"
$key = @{ "Idempotency-Key" = "prueba-$suffix" }
$incident = Api POST "/api/incidents/incidents" $report $wash.token $key
foreach ($i in 1..2) { $again = Api POST "/api/incidents/incidents" $report $wash.token $key }
$list = (Api GET "/api/incidents/incidents?vehicle_id=$($vehicle.id)" $null $rental.token).incidents
Check ($again.id -eq $incident.id -and @($list).Count -eq 1) "El reporte se envió 3 veces y hay un solo incidente"
$denied = Status-Of { Invoke-RestMethod -Uri "$Gateway/api/incidents/incidents/$($incident.id)" -Headers @{ Authorization = "Bearer $($other.token)" } }
Check ($denied -eq 404) "Una empresa ajena no puede verlo"
Check (Vehicle-Becomes "OUT_OF_SERVICE") "El vehículo quedó fuera de servicio por la gravedad del incidente"

Step "Subiendo la foto directo a MinIO"
$photo = New-Photo
$first = Announce $incident $photo $wash
$tampered = [byte[]]$photo.Clone(); $tampered[$tampered.Length - 1] = $tampered[$tampered.Length - 1] -bxor 1
$rejected = Status-Of { Send-File $first.upload $tampered }
Check ($rejected -ge 400 -and $rejected -lt 500) "MinIO rechazó un archivo alterado (HTTP $rejected)"
Send-File $first.upload $photo
$ready = Confirm-Evidence $incident $first.evidence $wash
Check ($ready.status -eq "READY") "Foto subida y verificada"
$temp = [IO.Path]::GetTempFileName()
Invoke-WebRequest -UseBasicParsing -Uri $ready.download_url -OutFile $temp
$same = (Sha256 ([IO.File]::ReadAllBytes($temp))) -eq (Sha256 $photo)
Remove-Item $temp
Check $same "La foto descargada es idéntica a la original"

$second = Api POST "/api/incidents/incidents" (@{ vehicle_id = $vehicle.id; type = "DAMAGE"; severity = "LOW"; title = "Segundo reporte"; description = "Misma foto" }) $rental.token
$reused = Announce $second $photo $rental
Check ($null -eq $reused.upload -and $reused.evidence.status -eq "READY") "La misma foto en otro incidente no se vuelve a subir"

Step "Derivando al taller"
Start-Sleep -Seconds $pause
$assigned = Api POST "/api/incidents/incidents/$($incident.id)/assign" @{ workshop_org_id = $shop.org } $rental.token
Check ($assigned.workshop_org_id -eq $shop.org) "La dueña derivó el incidente al taller"
$seen = Api GET "/api/incidents/incidents/$($incident.id)/evidences" $null $shop.token
Check (@($seen).Count -eq 1) "El taller ve el incidente y su foto"
Move-Incident $incident $shop "IN_REVIEW"
Start-Sleep -Seconds $pause
$diagnosis = @{ text = "Requiere pintura en la puerta" }
$keyD = @{ "Idempotency-Key" = "diagnostico-$suffix" }
foreach ($i in 1..2) { Api POST "/api/incidents/incidents/$($incident.id)/diagnoses" $diagnosis $shop.token $keyD | Out-Null }
$diagnoses = Api GET "/api/incidents/incidents/$($incident.id)/diagnoses" $null $rental.token
Check (@($diagnoses).Count -eq 1) "El diagnóstico se envió 2 veces y quedó registrado una sola vez"
Move-Incident $incident $shop "RESOLVED"
$forbidden = Status-Of { Invoke-RestMethod -Method Post -Uri "$Gateway/api/incidents/incidents/$($incident.id)/transition" -Headers @{ Authorization = "Bearer $($shop.token)" } -ContentType "application/json" -Body '{"to_status":"CLOSED"}' }
Check ($forbidden -eq 403) "El taller no puede cerrarlo: solo la dueña del vehículo"
Move-Incident $incident $rental "CLOSED"
Check (Vehicle-Becomes "AVAILABLE") "Al cerrarlo, el vehículo volvió a estar disponible"

Step "Comprobando avisos y monitor"
$synced = Wait-Until 30 {
    @(Notices $rental $incident.id).Count -eq 6 -and @(Notices $wash $incident.id).Count -eq 6 -and
    @(Notices $shop $incident.id).Count -eq 5 -and
    @($rental, $wash, $shop | Where-Object { (Projection $_ $incident.id).status -ne "CLOSED" }).Count -eq 0
}
Notices $rental $incident.id | Format-Table @{l = "Versión"; e = { $_.version } }, @{l = "Aviso de RentCar"; e = { $_.title } } -AutoSize |
    Out-String -Width 120 | Write-Host
Check $synced "RentCar, el lavadero y el taller recibieron sus avisos y ven el incidente cerrado en el monitor"

# --- Parte B --------------------------------------------------------------------
if ($Resiliencia) {
    Step "PARTE B - MinIO y RabbitMQ caídos"
    docker stop nexus-minio nexus-rabbitmq | Out-Null
    try {
        $offline = Api POST "/api/incidents/incidents" $report $wash.token
        Ok "El incidente se registró igual"
        $photoB = New-Photo
        $pending = Announce $offline $photoB $wash
        $code = Status-Of { Invoke-RestMethod -Method Post -Uri "$Gateway/api/incidents/incidents/$($offline.id)/evidences/$($pending.evidence.id)/confirm" -Headers @{ Authorization = "Bearer $($wash.token)" } }
        Check ($code -eq 503) "Sin MinIO la foto queda pendiente (HTTP 503) y el incidente sigue disponible"
    } finally {
        docker start nexus-minio nexus-rabbitmq | Out-Null
    }
    Info "Servicios arrancando de nuevo..."
    $uploaded = Wait-Until 60 {
        try { Send-File $pending.upload $photoB; (Confirm-Evidence $offline $pending.evidence $wash).status -eq "READY" } catch { $false }
    }
    Check $uploaded "Al volver MinIO, la foto se subió con la misma URL"
    $delivered = Wait-Until 90 { @(Notices $rental $offline.id).Count -eq 1 -and (Projection $rental $offline.id).version -eq 2 }
    if (-not $delivered) { Info "Avisos: $(@(Notices $rental $offline.id).Count) de 1. Versión en el monitor: $((Projection $rental $offline.id).version) de 2." }
    Check $delivered "Al volver RabbitMQ, llegaron el aviso y el estado al monitor, sin pérdidas"
}

Write-Host "`nPrueba de Incidentes superada." -ForegroundColor Green
if (-not $Resiliencia) { Write-Host "Agrega -Resiliencia para probar la caída de MinIO y RabbitMQ." }
