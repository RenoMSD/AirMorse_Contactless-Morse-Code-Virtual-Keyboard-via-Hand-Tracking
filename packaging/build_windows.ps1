# Build dist\AirMorse\AirMorse.exe and dist\AirMorse-windows.zip. Run from the project root.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

python -m pip install -e ".[dev]"
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "tests failed" }
python -m PyInstaller --noconfirm --clean --distpath dist --workpath build packaging\airmorse.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
Compress-Archive -Path dist\AirMorse -DestinationPath dist\AirMorse-windows.zip -Force
Write-Host "Done: dist\AirMorse-windows.zip"
