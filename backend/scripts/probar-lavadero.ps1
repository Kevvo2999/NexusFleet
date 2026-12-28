<#
.SYNOPSIS
  Prueba de extremo a extremo de las funciones del lavadero.

.DESCRIPTION
  Parte A (siempre):
    El lavadero registra a sus trabajadores, anota quién lavó el vehículo, lo
    entrega con firma y corrige un dato con su motivo. Después descarga el
    reporte en Excel y comprueba su contenido.

  Parte B (con -Resiliencia):
    Detiene MinIO y comprueba que ninguna entrega queda registrada sin su firma,
    que el reporte sigue saliendo, y que al volver la entrega se completa.

  -Abrir abre el Excel al terminar.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\scripts\probar-lavadero.ps1 -Resiliencia -Abrir
#>
param(
    [string] $Gateway = "http://localhost:8000",
    [switch] $Resiliencia,
    [switch] $Abrir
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

# Código HTTP de una petición con JSON que se espera que falle.
function Code-Of($Method, $Path, $Body, $Token) {
    return Status-Of {
        Invoke-RestMethod -Method $Method -Uri "$Gateway$Path" -Headers @{ Authorization = "Bearer $Token" } `
            -ContentType "application/json" -Body ([Text.Encoding]::UTF8.GetBytes(($Body | ConvertTo-Json)))
    }
}

function Save-Download($Path, $Token, $File) {
    Invoke-WebRequest -UseBasicParsing -Uri "$Gateway$Path" -Headers @{ Authorization = "Bearer $Token" } -OutFile $File
}

# Lee los textos y las imágenes de un .xlsx (es un zip) sin necesitar Excel.
function Read-Xlsx($File) {
    Add-Type -AssemblyName System.IO.Compression
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = [IO.Compression.ZipFile]::OpenRead($File)
    try {
        $reader = New-Object IO.StreamReader($zip.GetEntry("xl/sharedStrings.xml").Open(), [Text.Encoding]::UTF8)
        $text = $reader.ReadToEnd(); $reader.Close()
        $images = @($zip.Entries | Where-Object { $_.FullName -like "xl/media/*" }).Count
    } finally { $zip.Dispose() }
    return @{ text = $text; images = $images }
}

$signature = "iVBORw0KGgoAAAANSUhEUgAAAUAAAABuAQAAAAB+Ovf1AAACw0lEQVR4nO2XP27UQBTGf/Za2AXKuqTCPkIOAGQlDgLHiBBiTZWWI8AxKAibpCDH8AJFSq9IsQnOfBQz3rXHE9gGCaF91dP48/vzfW9m7EjsZvGOuD1wD9wD98C/DLypgkiNrErHa1I0PvaiSbtTak1Pd6vR5MVuwOsyn4WQo6prtcVw5U6SxhGXxM1w5Wc49TnReriyroKpU+mk85vUFhNMncGmmfzWFhOKaArpW+dDIWkSjGiAA+ffFm0Dehhspi2hk3X9cnIN5EHgerb1m4pPYMogsKkgq6y/hLLCjsgIuASShfXP4dF7rmZB4DlAbf0EHlzxwcYP8C3jxJ5KwkwUpCcDosbGAGjiJ4Qi2mBWw7aQZBzCj2h6flsC0Ql+12ebh05sS+kxXmpDIamZS53YTb+mLbAm7UbKAZd94DZ1rY90I2Wn4mu/+C3wgsPc8U3oG6fHtEkt3111X4KplRG94i6zrFcAl8HUJocXtIe9Z++CwLaEPLm0DCaLUaFJ56xncHD33J1P9f3N1JK0KHqKt0fBZpYAz1ykqAHamVfjd8ARGPUfeeeF9MPR2LcTX2rF3WRlg9dbYDVYiSEF3Obd2AxPamKgAlQOlh/jW9e1GbTIlB7FHTBZuKI8u/SBIcvwpAYnw5ALtfPN5u4p0+BzQbwY7EebOoLxFNRuPw5qPKbbAltrBuefrVEXIwWl1O3H0fRkXsTXbj8OUpf4CsLTUTGSVpI58lI3b7xikLSW2rkHXDOk0dZYjRVM6bFT45Rf+NMMLLsBWuUUta2xLXwuNmYg3aaOG58LZ2+jWOqSSdLEXndDq6FPRQJwaq+7nt0lTAMnRWHywWLE+CsnBsiTHhdnUTSX8XE2Yra5ym8yinv+FCV194qBQFM9Ca1Voe80T0JYRdFn/fbvNLFcpH/8hU0gwEXAdgLBv/YxvAf+p8BfJIZIqpCFkwIAAAAASUVORK5CYII="

function New-CompletedOrder {
    $vehicle = Api POST "/api/vehicles/vehicles" @{
        plate = "PB" + (Get-Random -Minimum 1000 -Maximum 9999)
        brand = "Toyota"; model = "Corolla"; year = 2022; branch = "Quito Norte"
    } $rental.token
    $order = Api POST "/api/services/requests" @{
        vehicle_id = $vehicle.id; provider_org_id = $wash.org; type = "WASH"
    } $rental.token
    foreach ($state in "ACCEPTED", "IN_PROGRESS", "COMPLETED") {
        $order = Api POST "/api/services/requests/$($order.id)/transition" @{ to_status = $state } $wash.token
    }
    return $order
}

function Register-Work($order, $worker) {
    return Api PUT "/api/services/requests/$($order.id)/work" @{
        worker_id = $worker.id; service = "Lavado completo y aspirado"; vehicle_color = "Rojo"; has_baby_seat = $true
    } $wash.token
}

$receipt = @{ signer_name = "Luis Vega"; signer_type = "COMPANY_EMPLOYEE"; signature_png = $signature }

# --- Preparación ----------------------------------------------------------------
Step "Comprobando que el backend responde"
$health = Api GET "/api/health"
Check ($health.services.'services-service'.status -eq "up") "services-service arriba"

$suffix = Get-Date -Format "MMddHHmmss"
$password = "Demo$($suffix)x"
Step "Creando organizaciones de prueba ($suffix)"
$orgs = @{}
foreach ($o in @(
        @{ key = "rental"; name = "RentCar Ecuador $suffix"; type = "RENTAL" },
        @{ key = "wash"; name = "Lavado Express $suffix"; type = "WASH_CENTER" },
        @{ key = "other"; name = "Empresa Ajena $suffix"; type = "WASH_CENTER" })) {
    $email = "$($o.key)-lav-$suffix@demo.nexus.ec"
    $reg = Api POST "/api/users/auth/register-organization" @{
        organization_name = $o.name; organization_type = $o.type
        full_name = "Admin $($o.key)"; email = $email; password = $password
    }
    $login = Api POST "/api/users/auth/login" @{ email = $email; password = $password }
    $orgs[$o.key] = @{ org = $reg.organization.id; token = $login.access_token }
}
$rental = $orgs.rental; $wash = $orgs.wash; $other = $orgs.other
Api POST "/api/users/organization-links" @{ provider_org_id = $wash.org } $rental.token | Out-Null
Ok "RentCar, Lavado Express y una empresa ajena"

# --- Parte A --------------------------------------------------------------------
Step "PARTE A - Trabajadores"
$ana = Api POST "/api/services/workers" @{ full_name = "Ana Pérez" } $wash.token
$beto = Api POST "/api/services/workers" @{ full_name = "Beto Núñez" } $wash.token
Check ((Code-Of POST "/api/services/workers" @{ full_name = "ana pérez" } $wash.token) -eq 409) "No se puede repetir un trabajador"
$foreign = Api GET "/api/services/workers" $null $other.token
Check (@($foreign | Where-Object { $_.id }).Count -eq 0) "Otra empresa no ve a los trabajadores del lavadero"

Step "Entrega con firma"
$order = New-CompletedOrder
Ok "Orden de lavado completada para el vehículo $($order.vehicle_plate)"
Check ((Code-Of POST "/api/services/requests/$($order.id)/delivery" $receipt $wash.token) -eq 409) "No se entrega sin registrar quién hizo el trabajo"
$order = Register-Work $order $ana
Ok "Trabajo registrado: $($order.worker_name), $($order.service)"
foreach ($i in 1..2) { $delivered = Api POST "/api/services/requests/$($order.id)/delivery" $receipt $wash.token }
Check ($delivered.delivered_at -and $delivered.version -eq $order.version + 1) "La entrega se envió 2 veces y quedó registrada una sola vez"
$file = [IO.Path]::GetTempFileName()
Save-Download "/api/services/requests/$($order.id)/signature" $rental.token $file
$same = [Convert]::ToBase64String([IO.File]::ReadAllBytes($file)) -eq $signature
Remove-Item $file
Check $same "RentCar puede ver la firma, idéntica a la original"

Step "Corrección con motivo"
$edit = @{ worker_id = $beto.id; service = "Lavado"; vehicle_color = "Rojo"; has_baby_seat = $true }
Check ((Code-Of PUT "/api/services/requests/$($order.id)/work" $edit $wash.token) -eq 409) "Después de la firma ya no se puede editar directamente"
$fix = @{ reason = "Se anotó el trabajador equivocado"; worker_id = $beto.id }
$key = @{ "Idempotency-Key" = "correccion-$suffix" }
foreach ($i in 1..2) { Api POST "/api/services/requests/$($order.id)/corrections" $fix $wash.token $key | Out-Null }
$corrections = Api GET "/api/services/requests/$($order.id)/corrections" $null $rental.token
$change = @($corrections)[0].changes.worker_name
Check (@($corrections).Count -eq 1 -and $change.from -eq "Ana Pérez" -and $change.to -eq "Beto Núñez") "La corrección guarda el valor anterior, el nuevo y el motivo"

$notified = Wait-Until 30 {
    $page = Api GET "/api/notifications/notifications?limit=100" $null $rental.token
    @($page.notifications | Where-Object { $_.entity_id -eq $order.id }).Count -eq 6
}
Check $notified "RentCar recibió los avisos de la entrega y de la corrección"

Step "Reporte en Excel"
$waiting = New-CompletedOrder
$today = Get-Date
$range = "from=$($today.AddDays(-1).ToString('yyyy-MM-dd'))&to=$($today.AddDays(1).ToString('yyyy-MM-dd'))"
$report = Join-Path ([IO.Path]::GetTempPath()) "Reporte-NexusFleet-$suffix.xlsx"
Save-Download "/api/services/reports/orders.xlsx?$range" $wash.token $report
$xlsx = Read-Xlsx $report
$missing = @("RentCar Ecuador $suffix", $order.vehicle_plate, "Beto Núñez", "Luis Vega", "Pendiente de entrega", "Se anotó el trabajador equivocado" |
    Where-Object { -not $xlsx.text.Contains($_) })
if ($missing.Count -gt 0) { Info "Falta en el reporte: $($missing -join ', ')" }
Check ($missing.Count -eq 0 -and $xlsx.images -eq 1) "El Excel incluye la entrega, la firma, la corrección y el vehículo pendiente"
Info "Guardado en $report"

# --- Parte B --------------------------------------------------------------------
if ($Resiliencia) {
    Step "PARTE B - MinIO caído"
    $waiting = Register-Work $waiting $ana
    docker stop nexus-minio | Out-Null
    try {
        Check ((Code-Of POST "/api/services/requests/$($waiting.id)/delivery" $receipt $wash.token) -eq 503) "Sin MinIO la entrega se rechaza (HTTP 503)"
        $current = Api GET "/api/services/requests/$($waiting.id)" $null $wash.token
        Check ($null -eq $current.delivered_at) "El vehículo sigue pendiente: no hay entregas sin firma"
        $temp = "$report.tmp"
        Save-Download "/api/services/reports/orders.xlsx?$range" $wash.token $temp
        $degraded = (Read-Xlsx $temp).text.Contains("Firma no disponible")
        Remove-Item $temp
        Check $degraded "El reporte sale igual, con el aviso 'Firma no disponible'"
    } finally {
        docker start nexus-minio | Out-Null
    }
    Info "MinIO arrancando de nuevo..."
    $completed = Wait-Until 60 {
        try { [bool](Api POST "/api/services/requests/$($waiting.id)/delivery" $receipt $wash.token).delivered_at } catch { $false }
    }
    Check $completed "Al volver MinIO, la entrega se completó"
}

Write-Host "`nPrueba del lavadero superada." -ForegroundColor Green
if ($Abrir) { Invoke-Item $report }
