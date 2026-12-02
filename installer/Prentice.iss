#ifndef AppVersion
  #define AppVersion "0.2.0"
#endif

[Setup]
AppId={{3E73293D-31B8-4E46-A80C-2C8D7160A94A}
AppName=Prentice
AppVersion={#AppVersion}
AppPublisher=Prentice
DefaultDirName={localappdata}\Programs\Prentice
DefaultGroupName=Prentice
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName=Prentice
UninstallDisplayIcon={app}\Prentice.exe
SetupIconFile=..\Medias\Prentice.ico
WizardStyle=modern
Compression=lzma2/ultra64
SolidCompression=yes
OutputDir=..\release
OutputBaseFilename=Prentice-{#AppVersion}-windows-x64-setup
VersionInfoCompany=Prentice
VersionInfoDescription=Prentice Developer Workbench Setup
VersionInfoVersion={#AppVersion}.0
VersionInfoProductName=Prentice
VersionInfoProductVersion={#AppVersion}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "german"; MessagesFile: "compiler:Languages\German.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[CustomMessages]
english.LaunchPrentice=Launch Prentice
turkish.LaunchPrentice=Prentice'i başlat
german.LaunchPrentice=Prentice starten
russian.LaunchPrentice=Запустить Prentice

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\Prentice.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Prentice"; Filename: "{app}\Prentice.exe"
Name: "{autodesktop}\Prentice"; Filename: "{app}\Prentice.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Prentice.exe"; Description: "{cm:LaunchPrentice}"; Flags: nowait postinstall skipifsilent
