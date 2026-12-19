<#
.SYNOPSIS
Startet dart-vision-scorer lokal auf 127.0.0.1:8000 (Standard) ueber die lokale .venv.
#>
param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8000,
    [switch]$AllowLan
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "Erstelle lokale .venv mit Python..."
    python -m venv .venv
    & $VenvPython -m pip install --upgrade pip
    & $VenvPython -m pip install -e .
}

$env:HOST = $BindHost
$env:PORT = [string]$Port
$env:ALLOW_LAN = if ($AllowLan) { "true" } else { "false" }

Write-Host "Starte dart-vision-scorer auf http://$($BindHost):$($Port) (ALLOW_LAN=$($env:ALLOW_LAN))"
& $VenvPython -m backend.api.app
