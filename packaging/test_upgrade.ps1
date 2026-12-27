# Instala uma versão com o nome antigo («Organizador de Artigos»), atualiza-a com o instalador novo e
# confirma que os dados se mantêm e que não sobra nada com o nome antigo. Corre no GitHub Actions.
# ATENÇÃO: instala mesmo a aplicação para o utilizador atual; não usar num computador de trabalho.
param([Parameter(Mandatory)][string]$Old, [Parameter(Mandatory)][string]$New)
$ErrorActionPreference = "Stop"

function Install([string]$exe) {
    # Sem /TASKS na segunda vez, o instalador repete as escolhas da instalação anterior.
    $arguments = @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CURRENTUSER") + $args
    $p = Start-Process $exe -ArgumentList $arguments -PassThru -Wait
    if ($p.ExitCode -ne 0) { throw "O instalador $exe terminou com o código $($p.ExitCode)" }
}
function Check([bool]$ok, [string]$what) {
    if (-not $ok) { throw "FALHOU: $what" }
    Write-Host "ok: $what"
}

$data = "$env:LOCALAPPDATA\OrganizadorArtigos"
$settings = "HKCU:\Software\OrganizadorArtigos\OrganizadorArtigos"
$menu = "HKCU:\Software\Classes\Directory\shell\OrganizadorArtigos"
$programs = [Environment]::GetFolderPath("Programs")
$desktop = [Environment]::GetFolderPath("Desktop")
$app = "$env:LOCALAPPDATA\Programs\OrganizadorArtigos"

Install $Old '/TASKS="desktopicon,contextmenu"'
Check (Test-Path "$app\OrganizadorArtigos.exe") "versão antiga instalada"
Check (Test-Path "$programs\Organizador de Artigos.lnk") "atalho antigo no menu Iniciar"
New-Item -ItemType Directory -Force $data | Out-Null
Set-Content "$data\notas.json" '{"teste": "nota"}'
Set-ItemProperty $settings language "fr"

Install $New
Check (Test-Path "$app\PaperGrove.exe") "PaperGrove.exe na pasta da versão anterior"
Check (-not (Test-Path "$app\OrganizadorArtigos.exe")) "executável antigo removido"
foreach ($folder in $programs, $desktop) {
    Check (Test-Path "$folder\PaperGrove.lnk") "atalho novo em $folder"
    Check (-not (Test-Path "$folder\Organizador de Artigos.lnk")) "atalho antigo removido de $folder"
}
Check ((Get-Content "$data\notas.json" -Raw).Trim() -eq '{"teste": "nota"}') "notas intactas"
Check ((Get-ItemProperty $settings).language -eq "fr") "definições intactas"
Check ((Get-ItemProperty "$menu\command")."(default)" -like "*PaperGrove.exe*") "menu de contexto abre o PaperGrove"
Check ((Get-ItemProperty $menu)."(default)" -like "*PaperGrove*") "menu de contexto com o nome novo"
$entries = @(Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*" |
    Where-Object { $_.DisplayName -match "PaperGrove|Organizador de Artigos" })
Check ($entries.Count -eq 1 -and $entries[0].DisplayName -like "PaperGrove*") "uma só entrada em Aplicações instaladas"

Install $New '/TASKS="desktopicon"'
Check (-not (Test-Path $menu)) "menu de contexto retirado quando a opção é desmarcada"
