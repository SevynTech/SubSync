; SubSync installer (Inno Setup 6). Built by build_dist.py from the files in dist\SubSync:
;   ISCC /DAppVersion=<version> installer\SubSync.iss
;
; It installs for the current user only, without administrator rights, because SubSync writes next to its own
; exe: the Python environment, the voices and words it has heard (the work folder), the logs and the settings.
; ProfMute's and FamilyCut's installers run this one silently, so they can use SubSync too.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{DC677040-BD60-4974-AA40-88BB3B43C18D}
AppName=SubSync
AppVersion={#AppVersion}
AppPublisher=SevynTech
AppPublisherURL=https://github.com/SevynTech/SubSync
AppSupportURL=https://github.com/SevynTech/SubSync/issues
DefaultDirName={autopf}\SubSync
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
; held by every open SubSync window (subsync.mark_running): setup and uninstall ask to close SubSync first
AppMutex=SevynTech.SubSync
; (see ProfMute's installer: uv makes a folder link for Python, which Redirection Guard would refuse)
RedirectionGuard=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=SubSync-Setup-{#AppVersion}
SetupIconFile=..\subsync.ico
UninstallDisplayIcon={app}\SubSync.exe
UninstallDisplayName=SubSync
VersionInfoVersion={#AppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
; Python and the libraries downloaded at the end
ExtraDiskSpaceRequired=1700000000

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut for SubSync"; GroupDescription: "Shortcuts:"; Flags: unchecked

[Files]
Source: "..\dist\SubSync\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\SubSync"; Filename: "{app}\SubSync.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\SubSync"; Filename: "{app}\SubSync.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[InstallDelete]
; installing over an older version: make the step below check the libraries again
Type: files; Name: "{app}\.venv\subsync-ready"

[Run]
Filename: "{app}\SubSync.exe"; Parameters: "--setup"; StatusMsg: "Downloading Python and the libraries SubSync uses, about 1.5 GB. This takes a few minutes..."; Flags: waituntilterminated; BeforeInstall: Downloading(True); AfterInstall: Downloading(False)
Filename: "{sys}\cmd.exe"; Parameters: "/c winget install --id Gyan.FFmpeg -e --silent --accept-source-agreements --accept-package-agreements"; StatusMsg: "Installing ffmpeg, the free video tool SubSync uses to read the sound..."; Flags: waituntilterminated runhidden; Check: FfmpegMissing
Filename: "{app}\SubSync.exe"; Description: "Open SubSync now"; Flags: nowait postinstall skipifsilent

[Code]
var
  RemoveWork: Boolean;

function FfmpegMissing(): Boolean;
begin
  Result := (FileSearch('ffmpeg.exe', GetEnv('PATH')) = '') and
            not FileExists(ExpandConstant('{localappdata}\Microsoft\WinGet\Links\ffmpeg.exe'));
end;

// The download reports no percentage: keep the bar moving so it does not look stuck.
procedure Downloading(Busy: Boolean);
begin
  if Busy then
    WizardForm.ProgressGauge.Style := npbstMarquee
  else
    WizardForm.ProgressGauge.Style := npbstNormal;
end;

// Only what the program itself writes, by name, and then its folder if nothing else is in it: the folder was chosen
// by the user, so it may hold things of theirs (an edition saved there, say).
procedure RemoveOwnFiles();
var
  App: String;
begin
  App := AddBackslash(ExpandConstant('{app}'));
  DelTree(App + 'work', True, True, True);
  DelTree(App + 'log', True, True, True);
  DeleteFile(App + 'subsync_settings.json');
  RemoveDir(ExpandConstant('{app}'));
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
    RemoveWork := (not UninstallSilent) and (MsgBox('SubSync will be removed. Also remove its settings and what it '
      + 'has heard (kept so a movie is quicker the second time)?' + #13#10#13#10
      + 'Your subtitle files are never removed.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES);
  if (CurUninstallStep = usPostUninstall) and RemoveWork then
    RemoveOwnFiles();
end;

[UninstallDelete]
; what SubSync downloaded or wrote by itself. Kept unless asked: the work folder, the logs and the settings.
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: filesandordirs; Name: "{app}\launcher\__pycache__"
Type: files; Name: "{app}\setup-log.txt"
Type: files; Name: "{app}\checked-files.json"
