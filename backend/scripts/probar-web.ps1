<#
.SYNOPSIS
  Prueba la web y crea una empresa con vehículos para verla.

.DESCRIPTION
  Todas las peticiones pasan por la dirección de la web, igual que las del
  navegador. Crea una empresa de renta con dos sucursales y ocho vehículos, y
  deja vehículos en cada estado con una orden de lavado, una de taller y un
  incidente grave. Al final muestra la cuenta para ingresar.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\scripts\probar-web.ps1 -Abrir
#>
param([string] $Web = "http://localhost:4200", [switch] $Abrir)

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
    $params = @{ Method = $Method; Uri = "$Web$Path"; Headers = $headers }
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

Step "Comprobando que la web responde"
$page = Invoke-WebRequest -UseBasicParsing "$Web/vehiculos"
Check ($page.Content -match "<app-root>") "La web carga en $Web"
Check ((Api GET "/v1/salud").status -eq "ok") "La web llega al backend"

$suffix = Get-Date -Format "MMddHHmmss"
$password = "Demo$($suffix)x"
Step "Creando la empresa de renta, el lavadero y el taller"
$orgs = @{}
foreach ($org in @(
        @{ key = "renta"; type = "RENTAL"; name = "RentCar Ecuador" },
        @{ key = "lavadero"; type = "WASH_CENTER"; name = "Lavadero Express" },
        @{ key = "taller"; type = "WORKSHOP"; name = "Taller Andino" })) {
    $email = "$($org.key)-web-$suffix@demo.nexus.ec"
    $created = Api POST "/v1/auth/registro" @{
        organization_name = $org.name; organization_type = $org.type
        full_name = "Admin $($org.name)"; email = $email; password = $password
    }
    $login = Api POST "/v1/auth/login" @{ email = $email; password = $password }
    $orgs[$org.key] = @{ id = $created.organization.id; email = $email; token = $login.access_token }
}
$token = $orgs.renta.token
foreach ($provider in "lavadero", "taller") {
    Api POST "/v1/vinculos" @{ provider_org_id = $orgs[$provider].id } $token | Out-Null
}
Ok "Empresas creadas y vinculadas"

Step "Registrando vehículos"
$quito = Api POST "/v1/sucursales" @{ name = "Quito Norte" } $token
$guayaquil = Api POST "/v1/sucursales" @{ name = "Guayaquil Aeropuerto" } $token
$cars = @(
    @("PDA-1042", "Kia", "Sportage", 2023, $quito), @("PDB-2310", "Chevrolet", "Onix", 2022, $quito),
    @("PCX-0877", "Toyota", "Corolla", 2021, $quito), @("PDF-4521", "Hyundai", "Tucson", 2024, $quito),
    @("GTB-3390", "Kia", "Río", 2022, $guayaquil), @("GSX-7715", "Suzuki", "Vitara", 2023, $guayaquil),
    @("GTC-5608", "Nissan", "Kicks", 2024, $guayaquil), @("GSM-1986", "Renault", "Duster", 2021, $guayaquil))
$vehicles = foreach ($car in $cars) {
    Api POST "/v1/vehiculos" @{ plate = $car[0]; brand = $car[1]; model = $car[2]; year = $car[3]; branch_id = $car[4].id } $token
}

foreach ($job in @(@("lavadero", "WASH", 0), @("taller", "MAINTENANCE", 5))) {
    $provider = $orgs[$job[0]]
    $order = Api POST "/v1/ordenes" @{ vehicle_id = $vehicles[$job[2]].id; provider_org_id = $provider.id; type = $job[1] } $token
    foreach ($state in "ACCEPTED", "IN_PROGRESS") {
        Api POST "/v1/ordenes/$($order.id)/transicion" @{ to_status = $state } $provider.token | Out-Null
    }
}
Api POST "/v1/incidentes" @{
    vehicle_id = $vehicles[2].id; type = "MECHANICAL_FAILURE"; severity = "HIGH"
    title = "Fuga de aceite"; description = "Mancha de aceite bajo el motor."
} $token | Out-Null

$deadline = (Get-Date).AddSeconds(30)
do {
    Start-Sleep -Seconds 1
    # Windows PowerShell 5.1 devuelve la lista JSON como un solo objeto: se separa aquí.
    $list = @(Api GET "/v1/vehiculos" $null $token | ForEach-Object { $_ })
    $states = @($list | ForEach-Object { $_.status } | Sort-Object -Unique)
} while ($states.Count -lt 4 -and (Get-Date) -lt $deadline)
Check ($list.Count -eq 8) "Ocho vehículos en dos sucursales"
Check ($states.Count -eq 4) "Hay vehículos disponibles, en lavado, en taller y fuera de servicio"

Write-Host "`nPrueba de la web superada. Ingresa en $Web con estas cuentas:" -ForegroundColor Green
Write-Host "   Empresa de renta: $($orgs.renta.email)"
Write-Host "   Lavadero:         $($orgs.lavadero.email)"
Write-Host "   Taller:           $($orgs.taller.email)"
Write-Host "   Contraseña:       $password (la misma para las tres)"
Write-Host "Cada pestaña guarda su propia sesión: abre dos y verás los cambios de una en la otra."
if ($Abrir) { Start-Process $Web }
