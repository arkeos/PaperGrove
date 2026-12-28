# Cria o pacote MSIX para a Microsoft Store, depois do PyInstaller (e do modelo semântico em models\).
# Requer o Windows SDK (makeappx e makepri). Resultado: dist\msix\PaperGrove-Store-<versão>.msix
# O pacote não vai assinado: é a Microsoft que o assina depois da certificação.
param([Parameter(Mandatory)][string]$AppVersion)
$ErrorActionPreference = "Stop"
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$out = "$root\dist\msix"
$layout = "$out\conteudo"
$sdk = (Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\10.*\x64\makeappx.exe" |
    Sort-Object { [version]$_.Directory.Parent.Name } | Select-Object -Last 1).DirectoryName

function Run([string]$tool) {
    & "$sdk\$tool" @args | Select-Object -Last 15 | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "$tool terminou com o código $LASTEXITCODE" }
}

if (Test-Path $out) { Remove-Item $out -Recurse -Force }
New-Item -ItemType Directory $layout | Out-Null

# A Store não aceita versões começadas por 0 e reserva o quarto número: 0.24.0 passa a 1.24.0.0.
$v = [version]$AppVersion
$packageVersion = "$($v.Major + 1).$($v.Minor).$($v.Build).0"
$identity = Get-Content "$PSScriptRoot\identity.json" -Raw -Encoding utf8 | ConvertFrom-Json
$manifest = Get-Content "$PSScriptRoot\AppxManifest.xml" -Raw -Encoding utf8
$values = @{ NAME = $identity.name; PUBLISHER = $identity.publisher
    PUBLISHER_DISPLAY_NAME = $identity.publisherDisplayName; VERSION = $packageVersion }
foreach ($key in $values.Keys) {
    $manifest = $manifest.Replace("@$key@", [Security.SecurityElement]::Escape($values[$key]))
}

# O índice dos ícones faz-se numa pasta só com eles: no conteúdo todo, o makepri tomava as pastas de
# outras bibliotecas por línguas.
$icons = "$out\icones"
New-Item -ItemType Directory $icons | Out-Null
Copy-Item "$PSScriptRoot\Assets" $icons -Recurse
[IO.File]::WriteAllText("$icons\AppxManifest.xml", $manifest)
Run makepri.exe createconfig /cf "$out\priconfig.xml" /dq en-US /pv 10.0.0 /o
$config = [xml](Get-Content "$out\priconfig.xml" -Raw)
$packaging = $config.SelectSingleNode("//packaging")  # criaria pacotes de recursos separados
if ($packaging) { [void]$packaging.ParentNode.RemoveChild($packaging) }
$config.Save("$out\priconfig.xml")
Run makepri.exe new /pr $icons /cf "$out\priconfig.xml" /mn "$icons\AppxManifest.xml" /of "$icons\resources.pri" /o

Copy-Item "$root\dist\PaperGrove\*" $layout -Recurse
Copy-Item "$root\models" "$layout\models" -Recurse
Copy-Item "$root\LICENSE" "$layout\LICENSE.txt"
Copy-Item "$icons\*" $layout -Recurse
Run makeappx.exe pack /d $layout /p "$out\PaperGrove-Store-$AppVersion.msix" /o
Remove-Item $layout, $icons -Recurse -Force
Write-Host "Pacote $packageVersion criado em dist\msix\"
