; ==============================================================================
; LUMAVOX STUDIO (v2.0) - INNO SETUP 6 INSTALLER SCRIPT
; ==============================================================================

#define MyAppName "LumaVox Studio"
#define MyAppVersion "2.0.0"
#define MyAppPublisher "Muallimun EdTech"
#define MyAppURL "https://www.muallimun.com"
#define MyAppRepoURL "https://github.com/muallimun/LumaVox-Studio"
#define MyAppExeName "LumaVoxStudio.exe"
#define MyDistDir "dist\LumaVoxStudio"

[Setup]
SourceDir=..
AppId={{C7E4A190-8B3D-4F52-A619-3D8E9F1B2026}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} v{#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppRepoURL}
AppUpdatesURL={#MyAppRepoURL}/releases
AppCopyright=Copyright (C) 2026 {#MyAppPublisher}

AppMutex=LumaVoxStudio_Running_Mutex
CloseApplications=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

DefaultDirName={localappdata}\Programs\LumaVoxStudio
DefaultGroupName={#MyAppName}
PrivilegesRequired=lowest
AllowNoIcons=yes

LicenseFile=LICENSE
OutputDir=installer_output
OutputBaseFilename=LumaVox_Studio_Setup
SetupIconFile=assets\app_icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName} (v{#MyAppVersion})

WizardStyle=modern
WizardSizePercent=115,115
ShowLanguageDialog=auto
DiskSpanning=no
Compression=lzma2/fast
LZMADictionarySize=16384
LZMANumBlockThreads=2
LZMAUseSeparateProcess=yes
SolidCompression=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce

[Dirs]
Name: "{app}\config"; Permissions: users-modify; Flags: uninsneveruninstall
Name: "{app}\cikti_sesler"; Permissions: users-modify; Flags: uninsneveruninstall
Name: "{app}\referans_sesler_ozel"; Permissions: users-modify; Flags: uninsneveruninstall

[Files]
Source: "{#MyDistDir}\*"; DestDir: "{app}"; Excludes: "config\*,\.lumavox_ref_cache*,cikti_sesler\*,referans_sesler_ozel\*,*.bak"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#MyDistDir}\config\factory_presets.json"; DestDir: "{app}\config"; Flags: ignoreversion
Source: "{#MyDistDir}\config\voice_pool.json"; DestDir: "{app}\config"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "{#MyDistDir}\config\tashkeel_sozluk.json"; DestDir: "{app}\config"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "{#MyDistDir}\config\pronunciation_lexicon.json"; DestDir: "{app}\config"; Flags: onlyifdoesntexist uninsneveruninstall

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\assets\app_icon.ico"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\assets\app_icon.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent
