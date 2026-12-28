# Instala o pacote da Store com um certificado de teste, abre a aplicação e confirma que os dados do
# investigador sobrevivem à desinstalação. Corre no GitHub Actions.
# Guardado com BOM: sem ele, o Windows PowerShell lê mal os acentos.
# ATENÇÃO: instala um certificado e a aplicação; não usar num computador de trabalho.
param([Parameter(Mandatory)][string]$Package)
$ErrorActionPreference = "Stop"

function Check([bool]$ok, [string]$what) {
    if (-not $ok) { throw "FALHOU: $what" }
    Write-Host "ok: $what"
}

$publisher = (Get-Content "$PSScriptRoot\identity.json" -Raw -Encoding utf8 | ConvertFrom-Json).publisher
$name = (Get-Content "$PSScriptRoot\identity.json" -Raw -Encoding utf8 | ConvertFrom-Json).name
$signed = "$env:TEMP\PaperGrove-assinado.msix"
Copy-Item $Package $signed -Force
$cert = New-SelfSignedCertificate -Type Custom -Subject $publisher -KeyUsage DigitalSignature `
    -CertStoreLocation "Cert:\CurrentUser\My" `
    -TextExtension @("2.5.29.37={text}1.3.6.1.5.5.7.3.3", "2.5.29.19={text}")
Export-Certificate -Cert $cert -FilePath "$env:TEMP\teste.cer" | Out-Null
Import-Certificate "$env:TEMP\teste.cer" -CertStoreLocation "Cert:\LocalMachine\TrustedPeople" | Out-Null
$signtool = (Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\10.*\x64\signtool.exe" |
    Sort-Object { [version]$_.Directory.Parent.Name } | Select-Object -Last 1).FullName
& $signtool sign /fd SHA256 /sha1 $cert.Thumbprint $signed
if ($LASTEXITCODE -ne 0) { throw "signtool terminou com o código $LASTEXITCODE" }

# Dados de quem já usava a versão do instalador.
$old = "$env:LOCALAPPDATA\OrganizadorArtigos"
$data = "$env:USERPROFILE\PaperGrove\data"
New-Item -ItemType Directory -Force $old | Out-Null
Set-Content "$old\notas.json" '{"teste": "nota"}'
Check (-not (Test-Path $data)) "ainda não há dados da edição da Store"

Add-AppxPackage $signed
$app = Get-AppxPackage $name
Check ($null -ne $app) "pacote instalado ($($app.PackageFullName))"
Start-Process "shell:AppsFolder\$($app.PackageFamilyName)!App"
$process = $null
for ($i = 0; $i -lt 60 -and -not ($process -and $process.MainWindowTitle); $i++) {
    Start-Sleep 1
    $process = Get-Process PaperGrove -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -like "$($app.InstallLocation)*" } | Select-Object -First 1
}
Check ($null -ne $process) "aplicação aberta a partir do pacote"
Check ($process.MainWindowTitle -like "PaperGrove*") "janela principal visível: $($process.MainWindowTitle)"
Start-Sleep 5
Check (-not (Get-Process -Id $process.Id).HasExited) "continua aberta"
Check ((Get-Content "$data\notas.json" -Raw).Trim() -eq '{"teste": "nota"}') "notas copiadas para $data"
Stop-Process -Id $process.Id
Start-Sleep 2

Remove-AppxPackage $app.PackageFullName
Check ($null -eq (Get-AppxPackage $name)) "pacote desinstalado"
Check (Test-Path "$data\notas.json") "notas intactas depois de desinstalar"
