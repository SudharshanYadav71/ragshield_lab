#Requires -Version 7.4
# The evidence reader runs independently and serves a fixed set of static files.
param([switch]$Standalone, [switch]$RequireEmployeeLogin)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$folder = Join-Path $root 'independent_evaluation'
$python = Join-Path $root '.venv\Scripts\python.exe'
$address = 'http://127.0.0.1:8021/'
if (-not (Test-Path -LiteralPath $python)) {
    $python = (Get-Command python.exe -CommandType Application -ErrorAction Stop).Source | Select-Object -First 1
}
$ports = [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
if (8021 -notin $ports.Port) {
    $childEnv = @{}
    foreach ($name in [Environment]::GetEnvironmentVariables().Keys) {
        if ($name -match '^(RAGSHIELD_|NORTHSTAR_|OPENROUTER_)') { $childEnv[$name] = $null }
    }
    $proc = Start-Process -FilePath $python -WorkingDirectory $folder -WindowStyle Hidden -Environment $childEnv -ArgumentList '-I -S serve.py' -PassThru
    for ($i=0; $i -lt 40; $i++) {
        if ($proc.HasExited) { throw "Evaluation service stopped. Check port 8021." }
        $ports = [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
        if (8021 -in $ports.Port) { break }
        Start-Sleep -Milliseconds 500
    }
}
$active = Invoke-WebRequest -Uri ($address + 'study.mjs') -TimeoutSec 6 -NoProxy
if ($active.Content.Trim() -ne (Get-Content -Raw -LiteralPath (Join-Path $folder 'study.mjs')).Trim()) {
    throw "Port 8021 is serving a different build. Check the process before using the evaluator."
}
Write-Output "Independent evaluation  $address"
if (-not $Standalone) {
    & (Join-Path $root 'scripts\start-northstar.ps1') -RequireEmployeeLogin:$RequireEmployeeLogin
    Write-Output 'Research Validation     http://127.0.0.1:8018/#/research-validation'
}
