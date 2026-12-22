<#
.SYNOPSIS
  Prueba de extremo a extremo del intercambio Firebase -> JWT de NEXUS FLEET (A2).

.DESCRIPTION
  1. Inicia sesión en Firebase Authentication con correo y contraseña.
  2. Envía el ID token de Firebase a POST /api/users/auth/firebase.
  3. Usa el JWT propio de NEXUS para consultar GET /api/users/me.
  La contraseña se pide en una ventana de Windows y nunca se muestra.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\scripts\probar-login-firebase.ps1 -ApiKey "AIza..." -Email "correo@ejemplo.com"
#>
param(
    [Parameter(Mandatory = $true)] [string] $ApiKey,
    [Parameter(Mandatory = $true)] [string] $Email,
    [string] $Gateway = "http://localhost:8000"
)

$ErrorActionPreference = "Stop"

function Show-HttpError($err) {
    try {
        $reader = New-Object System.IO.StreamReader($err.Exception.Response.GetResponseStream())
        Write-Host $reader.ReadToEnd() -ForegroundColor Red
    } catch {
        Write-Host $err.Exception.Message -ForegroundColor Red
    }
}

$cred = Get-Credential -UserName $Email -Message "Contraseña de Firebase"
if (-not $cred) { Write-Host "Cancelado." -ForegroundColor Yellow; exit 1 }
$password = $cred.GetNetworkCredential().Password

Write-Host "`n[1/3] Iniciando sesión en Firebase..." -ForegroundColor Cyan
try {
    $fb = Invoke-RestMethod -Method Post `
        -Uri "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=$ApiKey" `
        -ContentType "application/json" `
        -Body (@{ email = $Email; password = $password; returnSecureToken = $true } | ConvertTo-Json)
} catch { Show-HttpError $_; exit 1 }
Write-Host "      OK. UID de Firebase: $($fb.localId)" -ForegroundColor Green

Write-Host "[2/3] Intercambiando el token de Firebase por el JWT de NEXUS..." -ForegroundColor Cyan
try {
    $nx = Invoke-RestMethod -Method Post `
        -Uri "$Gateway/api/users/auth/firebase" `
        -ContentType "application/json" `
        -Body (@{ id_token = $fb.idToken } | ConvertTo-Json)
} catch { Show-HttpError $_; exit 1 }
Write-Host "      OK. Tipo: $($nx.token_type) | Vigencia: $($nx.expires_in) s" -ForegroundColor Green

Write-Host "[3/3] Consultando /me con el JWT de NEXUS..." -ForegroundColor Cyan
try {
    $me = Invoke-RestMethod -Uri "$Gateway/api/users/me" `
        -Headers @{ Authorization = "Bearer $($nx.access_token)" }
} catch { Show-HttpError $_; exit 1 }
Write-Host "      OK." -ForegroundColor Green
$me | Format-List

Write-Host "Prueba completada: Firebase autentica y NEXUS emite su propio JWT." -ForegroundColor Green
