<#
.SYNOPSIS
  Prueba las rutas /v1 y los identificadores del documento de diseño.

.DESCRIPTION
  Comprueba que los datos guardados antes de esta versión tienen ya su prefijo,
  que cada recurso responde en su ruta /v1 con identificadores
  <prefijo>-<UUIDv7>, y que las rutas anteriores e internas no se exponen.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\scripts\probar-rutas.ps1
#>
param([string] $Gateway = "http://localhost:8000")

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

# Código HTTP de una llamada que se espera que falle.
function Status-Of([scriptblock] $Call) {
    try { & $Call | Out-Null; return 200 }
    catch { return [int]$_.Exception.Response.StatusCode }
}

# Código HTTP de una lectura que se espera que falle.
function Code-Of($Path, $Token) {
    return Status-Of { Invoke-RestMethod -Uri "$Gateway$Path" -Headers @{ Authorization = "Bearer $Token" } }
}

function Check-Id($Id, $Prefix, $What) {
    Check ($Id -match "^$Prefix-[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[0-9a-f]{4}-[0-9a-f]{12}$") "$($What): $Id"
}

# Cuenta las filas de una tabla y cuántas siguen sin prefijo.
function Check-Stored($Database, $Table, $Column, $Prefix) {
    $sql = "SELECT count(*), count(*) FILTER (WHERE $Column NOT LIKE '$Prefix-%') FROM $Table;"
    $row = $sql | docker exec -i nexus-postgres sh -c "psql -U `$POSTGRES_USER -d $Database -At"
    if ($LASTEXITCODE -ne 0) { throw "No se pudo consultar $Database." }
    $total, $pending = "$row".Trim().Split("|")
    Check ($pending -eq "0") "$($Table): $total filas, todas con $Prefix-"
}

Step "Comprobando que el backend responde"
$health = Api GET "/v1/salud"
Check ($health.status -eq "ok") "Todos los servicios arriba"

Step "Datos guardados antes de esta versión"
Check-Stored "monitoring_db" "order_projections" "order_id" "ord"
Check-Stored "monitoring_db" "vehicle_projections" "vehicle_id" "veh"
Check-Stored "monitoring_db" "state_changes" "organization_id" "org"
Check-Stored "notifications_db" "notifications" "organization_id" "org"

$suffix = Get-Date -Format "MMddHHmmss"
$password = "Demo$($suffix)x"
Step "Usuarios: /v1/auth, /v1/usuarios, /v1/organizaciones y /v1/vinculos"
$orgs = @{}
foreach ($o in @(
        @{ key = "rental"; name = "RentCar Ecuador $suffix"; type = "RENTAL" },
        @{ key = "wash"; name = "Lavado Express $suffix"; type = "WASH_CENTER" })) {
    $email = "$($o.key)-rutas-$suffix@demo.nexus.ec"
    $reg = Api POST "/v1/auth/registro" @{
        organization_name = $o.name; organization_type = $o.type
        full_name = "Admin $($o.key)"; email = $email; password = $password
    }
    $login = Api POST "/v1/auth/login" @{ email = $email; password = $password }
    $orgs[$o.key] = @{ org = $reg.organization.id; token = $login.access_token }
}
$rental = $orgs.rental; $wash = $orgs.wash
Check-Id $rental.org "org" "Organización"
Check-Id (Api GET "/v1/usuarios/yo" $null $rental.token).id "usr" "Usuario"
Check ((Code-Of "/v1/organizaciones/$($wash.org)" $rental.token) -eq 404) "Una empresa sin vínculo no se puede ver"
Api POST "/v1/vinculos" @{ provider_org_id = $wash.org } $rental.token | Out-Null
$branch = Api POST "/v1/sucursales" @{ name = "Quito Norte" } $rental.token
Check ((Api GET "/v1/organizaciones/$($wash.org)" $null $rental.token).name -like "Lavado Express*") "Con el vínculo, sí"

Step "Vehículos, órdenes e incidentes"
$vehicle = Api POST "/v1/vehiculos" @{
    plate = "PB" + (Get-Random -Minimum 1000 -Maximum 9999)
    brand = "Toyota"; model = "Corolla"; year = 2022; branch_id = $branch.id
} $rental.token
Check-Id $vehicle.id "veh" "Vehículo"
$order = Api POST "/v1/ordenes" @{ vehicle_id = $vehicle.id; provider_org_id = $wash.org; type = "WASH" } $rental.token
Check-Id $order.id "ord" "Orden"
$incident = Api POST "/v1/incidentes" @{
    vehicle_id = $vehicle.id; order_id = $order.id; type = "DAMAGE"; severity = "LOW"
    title = "Rayón en la puerta"; description = "Puerta trasera"
} $wash.token
Check-Id $incident.id "inc" "Incidente"

Step "Avisos y monitoreo"
$deadline = (Get-Date).AddSeconds(30)
do {
    Start-Sleep -Seconds 1
    $notices = @((Api GET "/v1/notificaciones" $null $rental.token).notifications)
    $orders = @((Api GET "/v1/monitoreo/resumen" $null $rental.token).orders)
} while (($notices.Count -lt 2 -or $orders.Count -lt 1) -and (Get-Date) -lt $deadline)
Check ($notices.Count -eq 2 -and $orders.Count -eq 1) "Llegaron los dos avisos y la orden al monitor"
Check-Id $notices[0].id "ntf" "Aviso"
Check ($orders[0].order_id -eq $order.id) "El monitor usa el mismo identificador de la orden"

Step "Lo que no debe funcionar"
Check ((Code-Of "/v1/vehiculos/$($order.id)" $rental.token) -eq 422) "Un ord- no sirve donde se espera un veh-"
Check ((Code-Of "/api/vehicles/vehicles" $rental.token) -eq 404) "Las rutas anteriores ya no existen"
Check ((Code-Of "/v1/internal/vehicles/$($vehicle.id)" $rental.token) -eq 404) "Las rutas internas no se exponen"

Write-Host "`nPrueba de rutas e identificadores superada." -ForegroundColor Green
