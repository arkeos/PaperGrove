; Instalador Windows (Inno Setup 6). Compilar depois do PyInstaller:
;   iscc packaging\installer.iss
; Resultado: dist\installer\OrganizadorArtigos-Setup-<versão>.exe

#define AppName "Organizador de Artigos"
#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif
#define AppExe "OrganizadorArtigos.exe"

[Setup]
AppId={{7B0B4F6E-3C1D-4C3A-9F0B-2E7A3D5C9A11}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Organizador de Artigos
DefaultDirName={autopf}\OrganizadorArtigos
DefaultGroupName={#AppName}
; Instala só para o utilizador atual (não pede privilégios de administrador).
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist\installer
OutputBaseFilename=OrganizadorArtigos-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#AppExe}

[Languages]
Name: "portuguese"; MessagesFile: "compiler:Languages\Portuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\OrganizadorArtigos\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
