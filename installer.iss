
#define MyAppName "FilePilot"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "FilePilot"
#define MyAppExeName "FilePilot.exe"

[Setup]
AppId={{B41D2E93-7A62-4D58-9C35-7E91A6B42001}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\FilePilot
DefaultGroupName=FilePilot
OutputDir=release
OutputBaseFilename=FilePilot-Setup-1.0.0
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "dist\FilePilot\*"; DestDir: "{app}"; \
    Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\FilePilot"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\FilePilot"; \
    Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; \
    Description: "Launch FilePilot"; \
    Flags: postinstall nowait skipifsilent
