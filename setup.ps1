param([switch]$Clone)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (!(Test-Path ".venv\Scripts\python.exe")) {
    py -3.11 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Install 64-bit Python 3.11 from python.org first." }
}
$python = ".venv\Scripts\python.exe"
& $python -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed" }
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed" }
if ($Clone) {
    & $python -m pip install voxcpm
    if ($LASTEXITCODE -ne 0) { throw "VoxCPM install failed" }
}
& $python -m pip check
if ($LASTEXITCODE -ne 0) { throw "Dependency conflict; review pip output." }
New-Item -ItemType File -Force ".venv\setup-ok" | Out-Null
Write-Host "Setup complete. Run .\start.ps1"
