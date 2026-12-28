<#
.SYNOPSIS
  Prueba las sucursales y su relación con los vehículos.

.DESCRIPTION
  Comprueba que los vehículos anteriores quedaron vinculados con su sucursal, y
  que una empresa puede crear, renombrar y dar de baja las suyas sin ver ni usar
  las de otra. Después detiene users-service y comprueba que los vehículos se
  siguen consultando.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\scripts\probar-sucursales.ps1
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

# Código HTTP de una petición con JSON que se espera que falle.
function Code-Of($Method, $Path, $Body, $Token) {
    return Status-Of {
        Invoke-RestMethod -Method $Method -Uri "$Gateway$Path" -Headers @{ Authorization = "Bearer $Token" } `
            -ContentType "application/json" -Body ([Text.Encoding]::UTF8.GetBytes(($Body | ConvertTo-Json)))
    }
}

function Query($Database, $Sql) {
    $row = $Sql | docker exec -i nexus-postgres sh -c "psql -U `$POSTGRES_USER -d $Database -At"
    if ($LASTEXITCODE -ne 0) { throw "No se pudo consultar $Database." }
    return "$row".Trim()
}

function Wait-Until($Seconds, [scriptblock] $Condition) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    do {
        if (& $Condition) { return $true }
        Start-Sleep -Seconds 1
    } while ((Get-Date) -lt $deadline)
    return $false
}

function New-Vehicle($Branch) {
    return @{
        plate = "PB" + (Get-Random -Minimum 1000 -Maximum 9999)
        brand = "Toyota"; model = "Corolla"; year = 2022; branch_id = $Branch.id
    }
}

Step "Comprobando que el backend responde"
$health = Api GET "/v1/salud"
Check ($health.status -eq "ok") "Todos los servicios arriba"

Step "Vehículos guardados antes de esta versión"
$linked = Wait-Until 60 { (Query "vehicles_db" "SELECT count(*) FROM vehicles WHERE branch_id IS NULL;") -eq "0" }
$total = Query "vehicles_db" "SELECT count(*) FROM vehicles WHERE branch IS NOT NULL;"
Check $linked "$total vehículos que tenían la sucursal como texto, todos vinculados"

$suffix = Get-Date -Format "MMddHHmmss"
$password = "Demo$($suffix)x"
Step "Creando dos empresas y sus sucursales"
$orgs = @{}
foreach ($key in "rental", "other") {
    $email = "$key-suc-$suffix@demo.nexus.ec"
    Api POST "/v1/auth/registro" @{
        organization_name = "Renta $key $suffix"; organization_type = "RENTAL"
        full_name = "Admin $key"; email = $email; password = $password
    } | Out-Null
    $orgs[$key] = (Api POST "/v1/auth/login" @{ email = $email; password = $password }).access_token
}
$rental = $orgs.rental; $other = $orgs.other
$north = Api POST "/v1/sucursales" @{ name = "Quito Norte" } $rental
$south = Api POST "/v1/sucursales" @{ name = "Quito Sur" } $rental
$foreign = Api POST "/v1/sucursales" @{ name = "Quito Norte" } $other
Check ($north.id -match "^suc-[0-9a-f]{8}-[0-9a-f]{4}-7") "Sucursal: $($north.id)"
Check ($foreign.id -ne $north.id) "Dos empresas pueden tener su propia Quito Norte"
Check ((Code-Of POST "/v1/sucursales" @{ name = "quito norte" } $rental) -eq 409) "Dentro de una empresa el nombre no se repite"

Step "Vehículos por sucursal"
$vehicle = Api POST "/v1/vehiculos" (New-Vehicle $north) $rental
$path = "/v1/vehiculos/$($vehicle.id)"
Check ((Code-Of POST "/v1/vehiculos" (New-Vehicle $foreign) $rental) -eq 404) "No se puede usar la sucursal de otra empresa"
Api PATCH $path @{ branch_id = $south.id } $rental | Out-Null
$found = @(Api GET "/v1/vehiculos?branch_id=$($south.id)" $null $rental | ForEach-Object { $_ })
Check ($found.Count -eq 1 -and $found[0].id -eq $vehicle.id) "El vehículo pasó a Quito Sur y el filtro lo encuentra"

Step "Renombrar y dar de baja"
$renamed = Api PATCH "/v1/sucursales/$($south.id)" @{ name = "Quito Centro" } $rental
Check ($renamed.id -eq $south.id -and (Api GET $path $null $rental).branch_id -eq $south.id) "Cambió el nombre y el identificador sigue igual"
Api PATCH "/v1/sucursales/$($north.id)" @{ is_active = $false } $rental | Out-Null
Check ((Code-Of POST "/v1/vehiculos" (New-Vehicle $north) $rental) -eq 409) "Una sucursal de baja no admite vehículos nuevos"

Step "Monitoreo"
$seen = Wait-Until 30 {
    $vehicles = @((Api GET "/v1/monitoreo/resumen" $null $rental).vehicles)
    $vehicles.Count -eq 1 -and $vehicles[0].branch_id -eq $south.id
}
Check $seen "El monitor muestra el vehículo en su nueva sucursal"

Step "Deteniendo users-service"
docker compose stop users-service
try {
    Check ((Api GET $path $null $rental).id -eq $vehicle.id) "Los vehículos se siguen consultando"
    Check ((Code-Of POST "/v1/vehiculos" (New-Vehicle $south) $rental) -eq 503) "Registrar uno espera a que vuelva (HTTP 503)"
}
finally { docker compose start users-service }
$back = Wait-Until 60 { try { [bool](Api POST "/v1/vehiculos" (New-Vehicle $south) $rental).id } catch { $false } }
Check $back "Al volver users-service, el registro funciona"

Write-Host "`nPrueba de sucursales superada." -ForegroundColor Green
