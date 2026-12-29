; Inno Setup script for Zyoon Optimizer (build with: iscc installer\zyoon.iss)
; Produces dist\Zyoon-Setup.exe — a normal Windows installer with a wizard,
; Start-Menu entry, Desktop shortcut and an uninstaller in "Apps & features".

#define AppName        "Zyoon Optimizer"
#define AppVersion     "4.2.2"
#define AppPublisher   "Zyoon"
#define AppExe         "Zyoon.exe"
#define AppId          "{{3F7C2B54-9A61-4C0E-9B2A-6E1D7A4F0C31}"

[Setup]
AppId={#AppId}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\Zyoon
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableDirPage=no
OutputDir=..\dist
OutputBaseFilename=Zyoon-Setup
SetupIconFile=..\zyoon\ui\assets\zyoon.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
CloseApplications=no
LicenseFile=

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a Desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "autostart"; Description: "Start Zyoon with Windows (silent, no UAC prompt)"; GroupDescription: "Startup:"; Flags: unchecked

[Files]
Source: "..\dist\Zyoon.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\Zyoon-debug.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\Check Zyoon.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Parameters: "--register-autostart"; Flags: runhidden; Tasks: autostart
Filename: "{app}\{#AppExe}"; Description: "Start Zyoon Optimizer now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\{#AppExe}"; Parameters: "--remove-autostart"; Flags: runhidden; RunOnceId: "ZyoonAutostart"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
