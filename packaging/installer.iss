[Setup]
AppId=Yuejian.News.Desktop
AppName=月见 · TsukiDailyNews
AppVersion=4.5.1
AppVerName=月见 · TsukiDailyNews 4.5.1
DefaultDirName={localappdata}\Programs\TsukiDailyNews
DefaultGroupName=月见
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
DisableWelcomePage=no
OutputDir=..\dist
OutputBaseFilename=TsukiDailyNews-4.5.1-Setup
SetupIconFile=..\dist\TsukiDailyNews\app\daily.ico
UninstallDisplayIcon={app}\TsukiDailyNews.exe
Compression=lzma2/fast
SolidCompression=no
WizardStyle=modern
CloseApplications=no
[Files]
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "..\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\TsukiDailyNews\TsukiDailyNews.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\TsukiDailyNews\app\*"; DestDir: "{app}\app"; Flags: ignoreversion recursesubdirs
Source: "..\dist\TsukiDailyNews\runtime\*"; DestDir: "{app}\runtime"; Flags: ignoreversion recursesubdirs
Source: "..\dist\TsukiDailyNews\tools\*"; DestDir: "{app}\tools"; Flags: ignoreversion recursesubdirs
Source: "..\dist\TsukiDailyNews\licenses\*"; DestDir: "{app}\licenses"; Flags: ignoreversion recursesubdirs
[Icons]
Name: "{userprograms}\月见"; Filename: "{app}\TsukiDailyNews.exe"; WorkingDir: "{app}"; IconFilename: "{app}\app\TsukiMoon30.ico"
Name: "{userdesktop}\月见"; Filename: "{app}\TsukiDailyNews.exe"; WorkingDir: "{app}"; IconFilename: "{app}\app\TsukiMoon30.ico"
[UninstallRun]
Filename: "{app}\runtime\pythonw.exe"; Parameters: "-B ""{app}\app\remove_schedule.py"""; Flags: runhidden waituntilterminated
