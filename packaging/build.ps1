$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$root=(Get-Location).Path
$stage=Join-Path $root "build\stage"
$runtime=Join-Path $stage "runtime"
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item -ItemType Directory -Force $runtime | Out-Null
$python=(Get-Command python.exe).Source
$pythonRoot=Split-Path $python
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency install failed" }
& $python -m pip check
if ($LASTEXITCODE -ne 0) { throw "Broken dependencies" }
# Relocatable full Python distribution, including Tcl/Tk and venv/ensurepip.
& robocopy $pythonRoot $runtime /E /XD __pycache__ /NFL /NDL /NJH /NJS /NP
if ($LASTEXITCODE -ge 8) { throw "Python runtime copy failed" }
Copy-Item voiceapp $stage -Recurse
Copy-Item README.md,requirements.txt $stage
$compiler=Join-Path $env:WINDIR "Microsoft.NET\Framework64\v4.0.30319\csc.exe"
& $compiler /nologo /target:winexe /platform:x64 /reference:System.Windows.Forms.dll "/out:$stage\VoiceBridge.exe" packaging\Launcher.cs
if ($LASTEXITCODE -ne 0) { throw "EXE compile failed" }
Push-Location $stage
try {
    & "$runtime\python.exe" -I -c "import tkinter, torch, numpy, scipy, sounddevice, soundfile, faster_whisper, transformers; from piper_tts import PiperVoice; print(tkinter.Tcl().eval('info patchlevel'))"
    if ($LASTEXITCODE -ne 0) { throw "Bundled dependencies smoke test failed" }
    & "$runtime\python.exe" -c "from voiceapp import __version__; from voiceapp.profiles import ProfileStore; import voiceapp.app; print(__version__)"
    if ($LASTEXITCODE -ne 0) { throw "Bundled application import failed" }
} finally { Pop-Location }
$inno=Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"
if (!(Test-Path $inno)) {
    choco install innosetup -y --no-progress
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup install failed" }
}
& $inno packaging\VoiceBridge.iss
if ($LASTEXITCODE -ne 0) { throw "Installer build failed" }
$exe=Join-Path $root "dist\VoiceBridge-Setup-0.2.0.exe"
if (!(Test-Path $exe)) { throw "No installer output" }
$hash=(Get-FileHash $exe -Algorithm SHA256).Hash.ToLowerInvariant()
"$hash  VoiceBridge-Setup-0.2.0.exe" | Set-Content -Encoding ascii "$exe.sha256"
Get-Item $exe | Format-List Name,Length
