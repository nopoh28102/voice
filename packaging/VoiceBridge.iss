#define MyAppName "Voice Bridge AI"
#define MyAppVersion "0.2.0"
[Setup]
AppId=VoiceBridgeAI.nopoh28102
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Voice Bridge AI
DefaultDirName={localappdata}\Programs\VoiceBridge
DefaultGroupName={#MyAppName}
UninstallDisplayIcon={app}\VoiceBridge.exe
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename=VoiceBridge-Setup-0.2.0
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
SetupLogging=yes
CloseApplications=yes
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
[Files]
Source: "..\build\stage\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{group}\Voice Bridge AI"; Filename: "{app}\VoiceBridge.exe"
Name: "{autodesktop}\Voice Bridge AI"; Filename: "{app}\VoiceBridge.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\VoiceBridge.exe"; Description: "Launch Voice Bridge AI"; Flags: nowait postinstall skipifsilent
