; GameVoice AI — Windows yükleyicisi (Inno Setup 6)
; Derleme:  ISCC.exe /DAppVersion=1.3.0 installer\GameVoiceAI.iss
; Girdi:     dist\GameVoiceAI\  (pyinstaller --noconfirm GameVoiceAI.spec)
; Çıktı:     installer\Output\GameVoiceAI-Setup-<sürüm>.exe

#ifndef AppVersion
  #define AppVersion "1.3.0"
#endif
#define AppName "GameVoice AI"
#define AppExe "GameVoiceAI.exe"

[Setup]
AppId={{8F3B2C6E-4D1A-4E7B-9C55-6A2F1B9D0E31}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=GameVoice AI
; Yönetici izni gerekmez: kullanıcının kendi klasörüne kurulur
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DefaultDirName={autopf}\GameVoiceAI
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=GameVoiceAI-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19041
UninstallDisplayIcon={app}\{#AppExe}
CloseApplications=yes

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
; Ayar dosyası (API anahtarı) pakete GİRMEZ; uygulama ilk açılışta %APPDATA%\GameVoiceAI altında oluşturur
Source: "..\dist\GameVoiceAI\*"; DestDir: "{app}"; Excludes: "config.json,*.log"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; Kaldırırken açık uygulamayı kapat
Filename: "{cmd}"; Parameters: "/C taskkill /IM {#AppExe} /F"; Flags: runhidden; RunOnceId: "KillApp"

; Not: %APPDATA%\GameVoiceAI (ayarlar, ses önbelleği) kaldırmada silinmez; yeniden kurunca ayarlar korunur.
