#ifndef AppVersion
  #error AppVersion must be supplied by build.ps1
#endif
#ifndef BundleDir
  #error BundleDir must be supplied by build.ps1
#endif
#ifndef ReleaseDir
  #error ReleaseDir must be supplied by build.ps1
#endif

[Setup]
AppId={{963BB547-846A-4C8A-908C-84E056580E97}
AppName=Tony's Math Adventure Alpha
AppVersion={#AppVersion}
AppPublisher=Tony's Math Adventure
DefaultDirName={autopf}\TonysMathAdventureAlpha
DefaultGroupName=Tony's Math Adventure Alpha
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
UninstallDisplayIcon={app}\TonysMathAdventureAlpha.exe
OutputDir={#ReleaseDir}
OutputBaseFilename=TonysMathAdventure-{#AppVersion}-windows-x64-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
InfoBeforeFile=ALPHA-NOTES.txt
CloseApplications=yes
RestartApplications=no
SetupLogging=yes
VersionInfoVersion=0.5.0.1
VersionInfoDescription=Tony's Math Adventure Alpha Installer

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked

[Files]
Source: "{#BundleDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Tony's Math Adventure Alpha"; Filename: "{app}\TonysMathAdventureAlpha.exe"; WorkingDir: "{app}"
Name: "{group}\Alpha testing notes"; Filename: "{app}\_internal\ALPHA-NOTES.txt"
Name: "{autodesktop}\Tony's Math Adventure Alpha"; Filename: "{app}\TonysMathAdventureAlpha.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\TonysMathAdventureAlpha.exe"; Description: "Launch Tony's Math Adventure Alpha"; Flags: nowait postinstall skipifsilent runasoriginaluser
