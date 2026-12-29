<#
.SYNOPSIS
  Prueba la app móvil y deja una cuenta con órdenes para usarla en el teléfono.

.DESCRIPTION
  Todas las peticiones pasan por la dirección de la app, igual que las del
  teléfono. Crea una empresa de renta, un lavadero con un operador y un taller
  con un técnico, y deja órdenes en distintos estados. Se puede repetir: usa las
  mismas cuentas y solo agrega órdenes. Son cuentas de demostración para este equipo.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\probar-movil.ps1
#>
param([string] $App = "http://localhost:4300", [string] $Clave = "Lavado2026", [switch] $SinPausa)

$ErrorActionPreference = "Stop"

function Step($text) { Write-Host "`n>> $text" -ForegroundColor Cyan }
function Ok($text)   { Write-Host "   OK  $text" -ForegroundColor Green }
function Check($condition, $text) {
    if (-not $condition) { throw "FALLO: $text" }
    Ok $text
}

function Api($Method, $Path, $Body = $null, $Token = $null) {
    $headers = @{}
    if ($Token) { $headers.Authorization = "Bearer $Token" }
    $params = @{ Method = $Method; Uri = "$App$Path"; Headers = $headers }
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

# Windows PowerShell 5.1 devuelve una lista JSON como un solo objeto: se separa aquí.
function ApiList($Path, $Token) { @(Api GET $Path $null $Token | ForEach-Object { $_ }) }

function Login($Email) { (Api POST "/v1/auth/login" @{ email = $Email; password = $Clave }).access_token }

function Company($Email, $Name, $Type) {
    try { $token = Login $Email }
    catch {
        Api POST "/v1/auth/registro" @{
            organization_name = $Name; organization_type = $Type
            full_name = "Admin $Name"; email = $Email; password = $Clave
        } | Out-Null
        $token = Login $Email
    }
    @{ token = $token; id = (Api GET "/v1/organizaciones/mia" $null $token).id }
}

Step "Comprobando que la app responde"
$page = Invoke-WebRequest -UseBasicParsing "$App/"
Check ($page.Content -match "flutter_bootstrap") "La app carga en $App"
Check ((Api GET "/v1/salud").status -eq "ok") "La app llega al backend"

Step "Preparando la empresa de renta, el lavadero y el taller"
$operator = "operador@demo.nexus.ec"
$technician = "tecnico@demo.nexus.ec"
$rental = Company "renta@demo.nexus.ec" "RentCar Demo" "RENTAL"
$wash = Company "lavadero@demo.nexus.ec" "Lavadero Demo" "WASH_CENTER"
$workshop = Company "taller@demo.nexus.ec" "Taller Demo" "WORKSHOP"
foreach ($person in @(
        @{ org = $wash; name = "Luis Mora"; email = $operator; role = "OPERATOR" },
        @{ org = $workshop; name = "Ana Vera"; email = $technician; role = "TECHNICIAN" })) {
    if (@(ApiList "/v1/usuarios" $person.org.token | Where-Object { $_.email -eq $person.email }).Count -eq 0) {
        Api POST "/v1/usuarios" @{ full_name = $person.name; email = $person.email; password = $Clave; role = $person.role } $person.org.token | Out-Null
    }
}
$workers = ApiList "/v1/trabajadores" $wash.token
foreach ($name in "Pedro Ruiz", "Rosa Paz", "Iván Torres") {
    if (@($workers | Where-Object { $_.full_name -eq $name }).Count -eq 0) {
        Api POST "/v1/trabajadores" @{ full_name = $name } $wash.token | Out-Null
    }
}
$links = ApiList "/v1/vinculos" $rental.token
foreach ($provider in $wash, $workshop) {
    if (@($links | Where-Object { $_.provider_org_id -eq $provider.id }).Count -eq 0) {
        Api POST "/v1/vinculos" @{ provider_org_id = $provider.id } $rental.token | Out-Null
    }
}
$operatorToken = Login $operator
Ok "Cuentas listas"

Step "Preparando vehículos y órdenes"
$branch = ApiList "/v1/sucursales" $rental.token | Select-Object -First 1
if (-not $branch) { $branch = Api POST "/v1/sucursales" @{ name = "Quito Norte" } $rental.token }
$known = ApiList "/v1/vehiculos" $rental.token
foreach ($car in @(
        @("PDM-1042", "Kia", "Sportage"), @("PDM-2310", "Chevrolet", "Onix"), @("PCM-0877", "Toyota", "Corolla"),
        @("PDM-4521", "Hyundai", "Tucson"), @("GTM-3390", "Kia", "Río"), @("GSM-7715", "Suzuki", "Vitara"))) {
    if (@($known | Where-Object { $_.plate -eq $car[0] }).Count -eq 0) {
        Api POST "/v1/vehiculos" @{ plate = $car[0]; brand = $car[1]; model = $car[2]; year = 2023; branch_id = $branch.id } $rental.token | Out-Null
    }
}
$vehicles = ApiList "/v1/vehiculos" $rental.token

# Un vehículo admite una sola orden activa: se usan los que están libres.
function FreeVehicles {
    $busy = @(ApiList "/v1/ordenes" $rental.token | Where-Object { $_.status -in "PENDING", "ACCEPTED", "IN_PROGRESS" } | ForEach-Object { $_.vehicle_id })
    @($vehicles | Where-Object { $_.status -ne "OUT_OF_SERVICE" -and $_.id -notin $busy })
}
function NewOrder($Vehicle, $Notes) {
    Api POST "/v1/ordenes" @{ vehicle_id = $Vehicle.id; provider_org_id = $wash.id; type = "WASH"; notes = $Notes } $rental.token
}
$notes = "Lavado completo, interior y exterior.", "Aspirar el maletero.", "Entregar antes de las 17:00.", "Lavado exterior.", "Lavado completo."
$free = @(FreeVehicles)
# El último vehículo libre queda para la orden que se crea al final.
for ($i = 0; $i -lt [Math]::Min($free.Count - 1, 5); $i++) {
    $order = NewOrder $free[$i] $notes[$i]
    if ($i -ge 3) {
        foreach ($state in @("ACCEPTED", "IN_PROGRESS")[0..($i - 3)]) {
            Api POST "/v1/ordenes/$($order.id)/transicion" @{ to_status = $state } $operatorToken | Out-Null
        }
    }
}
Check (@(ApiList "/v1/ordenes" $operatorToken).Count -gt 0) "El operador ve sus órdenes"

# La dirección de este equipo en la red de la casa, sin las de Docker o WSL.
$ip = $null
if (Get-Command Get-NetIPConfiguration -ErrorAction SilentlyContinue) {
    $ip = Get-NetIPConfiguration |
        Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq "Up" -and $_.InterfaceAlias -notmatch "vEthernet|VPN" } |
        ForEach-Object { $_.IPv4Address.IPAddress } | Select-Object -First 1
}
$port = ([Uri] $App).Port

Write-Host "`nPrueba de la app superada." -ForegroundColor Green
if ($ip) { Write-Host "   En el iPhone (Safari, mismo wifi):  http://$($ip):$port" }
else { Write-Host "   En el iPhone usa la IP de este equipo (la muestra ipconfig) con :$port" }
Write-Host "   En este PC:   $App"
Write-Host "   Operador del lavadero:  $operator"
Write-Host "   Técnico del taller:     $technician"
Write-Host "   Contraseña de ambos:    $Clave"

if ($SinPausa) { return }
Read-Host "`n1. Ingresa en la app como operador y presiona Enter aquí para enviarle una orden nueva"
$free = @(FreeVehicles)
if ($free.Count -eq 0) { Write-Host "   Todos los vehículos tienen una orden activa: finaliza alguna en la app." -ForegroundColor Yellow }
else {
    $order = NewOrder $free[0] "Orden enviada desde el PC."
    Ok "Orden enviada para $($order.vehicle_plate). Debe aparecer sola, con un aviso."
}

Read-Host "`n2. Acepta esa orden, termínala, registra el trabajo y entrégala con una firma. Después presiona Enter aquí"
$delivered = @(ApiList "/v1/ordenes" $rental.token | Where-Object { $_.delivered_at })
if ($delivered.Count -eq 0) { Write-Host "   Todavía no hay entregas firmadas." -ForegroundColor Yellow }
foreach ($order in $delivered) {
    Ok "$($order.vehicle_plate): $($order.service). Lo hizo $($order.worker_name), lo recibió $($order.signer_name)."
}

Read-Host "`n3. Abre otra orden, reporta un incidente con una foto y presiona Enter aquí para derivarlo al taller"
# La respuesta trae la lista dentro de un objeto, así que no hace falta separarla.
$pending = @((Api GET "/v1/incidentes?limit=100" $null $rental.token).incidents | Where-Object { -not $_.workshop_org_id -and $_.status -in "REPORTED", "IN_REVIEW" })
if ($pending.Count -eq 0) { Write-Host "   No hay incidentes nuevos. Reporta uno y vuelve a ejecutar esta prueba." -ForegroundColor Yellow; return }
foreach ($incident in $pending) {
    Api POST "/v1/incidentes/$($incident.id)/derivacion" @{ workshop_org_id = $workshop.id } $rental.token | Out-Null
    Ok "Incidente de $($incident.plate) derivado al Taller Demo"
}
Write-Host "`n4. En la app, cierra sesión e ingresa como técnico: verás el incidente en la pestaña Incidentes." -ForegroundColor Green
