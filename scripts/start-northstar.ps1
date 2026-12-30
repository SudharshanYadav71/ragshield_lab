#Requires -Version 7.4
# Start two independent loopback services. Run from this checkout with PowerShell.
param(
    [string]$ChatFolder = (Join-Path $PSScriptRoot '..\..\Northstar-Chat'),
    [ValidateRange(10,600)][int]$StartupTimeoutSeconds = 150,
    [switch]$RequireEmployeeLogin
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$chat = (Resolve-Path -LiteralPath $ChatFolder).Path
$workspace = Join-Path $root '.local\northstar'
$link = Join-Path $workspace 'link.json'
$api = 'http://127.0.0.1:8018/api/v1/dashboard'
$bot = 'http://127.0.0.1:8020/api/status'
$admin = if ($env:RAGSHIELD_TOKEN) { $env:RAGSHIELD_TOKEN } else { 'demo' }
function Test-NorthstarPort([int]$Port) {
    $bound = [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
    return $Port -in $bound.Port
}
function Wait-NorthstarPort([int]$Port, $Process) {
    $elapsed = [System.Diagnostics.Stopwatch]::StartNew()
    while ($elapsed.Elapsed.TotalSeconds -lt $StartupTimeoutSeconds) {
        if ($Process.HasExited) { throw "Service on $Port exited. See .local\northstar for logs." }
        if (Test-NorthstarPort $Port) { return }
        Start-Sleep -Milliseconds 500
    }
    if (Test-NorthstarPort $Port) { return }
    throw "Service on $Port did not start within $StartupTimeoutSeconds seconds. Check .local\northstar for logs."
}
foreach ($file in @((Join-Path $root 'frontend\dist\index.html'),(Join-Path $root '.venv\Scripts\python.exe'),(Join-Path $chat '.venv\Scripts\python.exe'),(Join-Path $chat 'checks.py'))) {
    if (-not (Test-Path -LiteralPath $file)) { throw "Missing $file. Follow docs/northstar.md for initial setup." }
}
New-Item -ItemType Directory -Path $workspace -Force | Out-Null
if (-not (Test-NorthstarPort 8018)) {
    $p = Start-Process -FilePath (Join-Path $root '.venv\Scripts\python.exe') -WorkingDirectory $root -Environment @{RAGSHIELD_WORKSPACE=$workspace} -WindowStyle Hidden -PassThru -RedirectStandardError (Join-Path $workspace 'dashboard.log') -ArgumentList '-m uvicorn backend.app.connected:create_connected --factory --host 127.0.0.1 --port 8018 --no-proxy-headers --no-access-log'
    Wait-NorthstarPort 8018 $p
}
if (-not (Test-Path -LiteralPath $link)) { throw "No Northstar connection file. Check port 8018." }
if (-not (Test-NorthstarPort 8020)) {
    $childEnv = @{
        NORTHSTAR_MODEL_ENV = (Join-Path $root '.env')
        NORTHSTAR_LINK = $link
        NORTHSTAR_SHIELD_PORT = '8018'
        NORTHSTAR_REQUIRE_LOGIN = $(if ($RequireEmployeeLogin) { '1' } else { '0' })
        OPENBLAS_NUM_THREADS='1'
    }
    foreach ($entry in (Get-ChildItem Env: | Where-Object { $_.Name -like 'RAGSHIELD_*' })) {
        $childEnv[$entry.Name] = $null
    }
    $p = Start-Process -FilePath (Join-Path $chat '.venv\Scripts\python.exe') -WorkingDirectory $chat -Environment $childEnv -WindowStyle Hidden -PassThru -RedirectStandardError (Join-Path $workspace 'chat.log') -ArgumentList '-m uvicorn app:app --host 127.0.0.1 --port 8020 --no-proxy-headers --no-access-log'
    Wait-NorthstarPort 8020 $p
}
$dashboard = Invoke-RestMethod -Uri $api -Headers @{Authorization="Bearer $admin"} -TimeoutSec $StartupTimeoutSeconds
if (-not ($dashboard.bindings | Where-Object { $_.name -eq 'northstar-handbook' -and $_.available })) {
    throw 'The two running services are not linked. Check the documented ports and connection file.'
}
if ($RequireEmployeeLogin) {
    $denied = $false
    try { Invoke-RestMethod -Uri $bot -TimeoutSec 10 | Out-Null }
    catch { if ([int]$_.Exception.Response.StatusCode -ne 401) {throw}; $denied=$true }
    if (-not $denied) { throw 'The running chatbot allows demo access. Restart it with mandatory login.' }
}
Write-Output 'Dashboard  http://127.0.0.1:8018/#/red-team-scans'
Write-Output 'Chatbot    http://127.0.0.1:8020/'
