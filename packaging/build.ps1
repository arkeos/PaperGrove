# Constrói o executável e o instalador no Windows.
# Requisitos: Python 3.11+ e Inno Setup 6 (https://jrsoftware.org/isinfo.php).
# Uso, a partir da raiz do repositório:   powershell -ExecutionPolicy Bypass -File packaging\build.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

python -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python packaging\get_tessdata.py
.\.venv\Scripts\python packaging\get_model.py
.\.venv\Scripts\python packaging\dev_stats.py
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\pyinstaller packaging\organizador.spec --noconfirm

$version = (.\.venv\Scripts\python -c "import organizador; print(organizador.__version__)").Trim()
$iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (-not (Test-Path $iscc)) { $iscc = "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" }
& $iscc "/DAppVersion=$version" packaging\installer.iss
Write-Host "Instalador criado em dist\installer\"
