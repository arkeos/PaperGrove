; Instalador Windows (Inno Setup 6). Compilar depois do PyInstaller:
;   iscc packaging\installer.iss
; Resultado: dist\installer\PaperGrove-Setup-<versão>.exe

#define AppName "PaperGrove"
#ifndef AppVersion
  #define AppVersion "0.9.0"
#endif
#define AppExe "PaperGrove.exe"
#define AppURL "https://github.com/arkeos/PaperGrove"

[Setup]
; O AppId não muda: é ele que faz a instalação atualizar o «Organizador de Artigos» (nome até à 0.19.2).
AppId={{7B0B4F6E-3C1D-4C3A-9F0B-2E7A3D5C9A11}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=PaperGrove
AppPublisherURL={#AppURL}
AppCopyright=© 2026 António Jorge Costa
AppSupportURL={#AppURL}/issues
AppComments=Organiza artigos em PDF por tema e exporta referências RIS (EndNote, Zotero, Mendeley).
VersionInfoVersion={#AppVersion}
VersionInfoDescription=Instalador do {#AppName}
DefaultDirName={autopf}\PaperGrove
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
; Instala só para o utilizador atual (não pede privilégios de administrador).
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist\installer
OutputBaseFilename=PaperGrove-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
WizardSizePercent=110
; Mostra a licença sem exigir que seja aceite: a AGPL não o pede para usar a aplicação (secção 9).
InfoBeforeFile=..\LICENSE
SetupIconFile=icon.ico
WizardImageFile=wizard-large.bmp,wizard-large-200.bmp
WizardSmallImageFile=wizard-small.bmp,wizard-small-200.bmp
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
; Fecha a aplicação se estiver aberta durante uma atualização.
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "portuguese"; MessagesFile: "compiler:Languages\Portuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"
; O Inno Setup 6 não instala a tradução chinesa: vai nesta pasta, tal como está no repositório deles (6.7.0).
Name: "chinese"; MessagesFile: "ChineseSimplified.isl"
; O ficheiro árabe tem RightToLeft=yes: o assistente fica espelhado.
Name: "arabic"; MessagesFile: "compiler:Languages\Arabic.isl"

[CustomMessages]
portuguese.ContextMenu=Adicionar «Organizar com o PaperGrove» ao menu das pastas (clique direito)
english.ContextMenu=Add "Organise with PaperGrove" to the folder right-click menu
french.ContextMenu=Ajouter « Organiser avec PaperGrove » au menu des dossiers (clic droit)
chinese.ContextMenu=在文件夹右键菜单中添加“用 PaperGrove 整理”
arabic.ContextMenu=إضافة «تنظيم باستخدام PaperGrove» إلى قائمة المجلدات (النقر بالزر الأيمن)
portuguese.ContextMenuVerb=Organizar com o PaperGrove
english.ContextMenuVerb=Organise with PaperGrove
french.ContextMenuVerb=Organiser avec PaperGrove
chinese.ContextMenuVerb=用 PaperGrove 整理
arabic.ContextMenuVerb=تنظيم باستخدام PaperGrove
portuguese.TypeFull=Completa (com agrupamento semântico)
english.TypeFull=Full (with semantic grouping)
french.TypeFull=Complète (avec regroupement sémantique)
chinese.TypeFull=完整安装（含语义分组）
arabic.TypeFull=كامل (مع التجميع الدلالي)
portuguese.TypeCompact=Compacta (sem o modelo semântico, menos ~130 MB)
english.TypeCompact=Compact (without the semantic model, ~130 MB less)
french.TypeCompact=Compacte (sans le modèle sémantique, ~130 Mo de moins)
chinese.TypeCompact=精简安装（不含语义模型，约少 130 MB）
arabic.TypeCompact=مختصر (دون النموذج الدلالي، أقل بنحو 130 MB)
portuguese.TypeCustom=Personalizada
english.TypeCustom=Custom
french.TypeCustom=Personnalisée
chinese.TypeCustom=自定义
arabic.TypeCustom=مخصص
portuguese.CompSemantic=Agrupamento semântico (modelo de linguagem multilingue, ~130 MB)
english.CompSemantic=Semantic grouping (multilingual language model, ~130 MB)
french.CompSemantic=Regroupement sémantique (modèle de langue multilingue, ~130 Mo)
chinese.CompSemantic=语义分组（多语言语言模型，约 130 MB）
arabic.CompSemantic=التجميع الدلالي (نموذج لغوي متعدد اللغات، نحو 130 MB)
portuguese.AppLanguageCode=pt
english.AppLanguageCode=en
french.AppLanguageCode=fr
chinese.AppLanguageCode=zh
arabic.AppLanguageCode=ar
portuguese.IconComment=Organizar artigos em PDF por tema
english.IconComment=Organise PDF articles by topic
french.IconComment=Organiser des articles PDF par thème
chinese.IconComment=按主题整理 PDF 文章
arabic.IconComment=تنظيم مقالات PDF حسب الموضوع
portuguese.Integration=Integração com o Windows:
english.Integration=Windows integration:
french.Integration=Intégration à Windows :
chinese.Integration=Windows 集成：
arabic.Integration=التكامل مع Windows:

[Types]
Name: "full"; Description: "{cm:TypeFull}"
Name: "compact"; Description: "{cm:TypeCompact}"
Name: "custom"; Description: "{cm:TypeCustom}"; Flags: iscustom

[Components]
Name: "main"; Description: "{#AppName}"; Types: full compact custom; Flags: fixed
Name: "semantic"; Description: "{cm:CompSemantic}"; Types: full

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "contextmenu"; Description: "{cm:ContextMenu}"; GroupDescription: "{cm:Integration}"

[InstallDelete]
; Remove ficheiros de uma versão anterior que já não existam nesta.
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\models"
; Nome antigo da aplicação (até à 0.19.2): executável e atalhos.
Type: files; Name: "{app}\OrganizadorArtigos.exe"
Type: files; Name: "{autoprograms}\Organizador de Artigos.lnk"
Type: files; Name: "{autodesktop}\Organizador de Artigos.lnk"

[Files]
Source: "..\dist\PaperGrove\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "..\models\*"; DestDir: "{app}\models"; Components: semantic; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; Comment: "{cm:IconComment}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
; As chaves mantêm o nome antigo, «OrganizadorArtigos»: guardam as definições de quem já usava a aplicação
; e a entrada do menu de contexto é substituída em vez de ficar repetida.
; Idioma inicial da aplicação = idioma escolhido no instalador (só se ainda não houver escolha).
Root: HKCU; Subkey: "Software\OrganizadorArtigos\OrganizadorArtigos"; ValueType: string; ValueName: "language"; ValueData: "{cm:AppLanguageCode}"; Flags: createvalueifdoesntexist
; Clique direito numa pasta (e no fundo de uma pasta aberta) → abre e analisa essa pasta.
Root: HKA; Subkey: "Software\Classes\Directory\shell\OrganizadorArtigos"; ValueType: string; ValueName: ""; ValueData: "{cm:ContextMenuVerb}"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\Directory\shell\OrganizadorArtigos"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#AppExe}"",0"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\Directory\shell\OrganizadorArtigos\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\Directory\Background\shell\OrganizadorArtigos"; ValueType: string; ValueName: ""; ValueData: "{cm:ContextMenuVerb}"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\Directory\Background\shell\OrganizadorArtigos"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#AppExe}"",0"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\Directory\Background\shell\OrganizadorArtigos\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%V"""; Tasks: contextmenu
; Sem a opção do menu de contexto, tira a entrada de uma versão anterior (apontava para o executável antigo).
Root: HKA; Subkey: "Software\Classes\Directory\shell\OrganizadorArtigos"; ValueType: none; Flags: deletekey; Tasks: not contextmenu
Root: HKA; Subkey: "Software\Classes\Directory\Background\shell\OrganizadorArtigos"; ValueType: none; Flags: deletekey; Tasks: not contextmenu

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
; Atualização automática: a app corre o instalador com /SILENT /RELAUNCH=1 e fecha-se;
; no fim, o instalador volta a abri-la.
Filename: "{app}\{#AppExe}"; Flags: nowait; Check: ShouldRelaunch

[Code]
function ShouldRelaunch: Boolean;
begin
  Result := WizardSilent and (ExpandConstant('{param:RELAUNCH|0}') = '1');
end;
