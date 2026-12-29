; DYS-fr 2: one installer, no administrator rights, nothing to install before.
; Compiled by build.py. With /DTestBuild it becomes a separate product (other AppId, folder and
; data), so it can be installed and removed without touching a real DYS-fr.
; Requires Inno Setup 6.3 or newer.

#ifndef AppVersion
  #error Compile it with build.py installer
#endif

#ifdef TestBuild
  #define Product "DYS-fr prueba"
  #define ProductId "{{B7C1D8E2-52B4-4B0B-9C0E-6B2F1D3A7E11}"
  #define DataFolder "DYS-fr prueba"
  #define MutexName "DYS-fr-2-prueba"
#else
  #define Product "DYS-fr"
  #define ProductId "{{4E0A6F0C-3C1B-4D59-9A7D-2F6C8B51D2A4}"
  #define DataFolder "DYS-fr"
  ; Same name as MUTEX in src/dysfr/platform/instance.py.
  #define MutexName "DYS-fr-2"
#endif
; Version 0.1: installed for the whole computer, in Program Files.
#define OldKey "SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{8EFBD1E9-CC98-4D95-8C98-D0C7F0A0E6E8}_is1"

[Setup]
AppId={#ProductId}
AppName={#Product}
AppVersion={#AppVersion}
AppVerName={#Product} {#AppVersion}
AppPublisher=DYS-fr
VersionInfoVersion={#NumericVersion}
; Per user this is %LOCALAPPDATA%\Programs; for the whole computer, Program Files.
DefaultDirName={autopf}\{#Product}
DisableDirPage=auto
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\DYS-fr.exe
UninstallDisplayName={#Product}
SetupIconFile=logo.ico
; Explorer remembers the icon of a program: this makes it look again after an update.
ChangesAssociations=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
PrivilegesRequired=lowest
; The first page of screens.iss asks, instead of a box before the wizard.
PrivilegesRequiredOverridesAllowed=commandline
; Minutes, not hours: 0.1 needed 8 h to save 13 % of the size.
Compression=lzma2/fast
SolidCompression=no
LZMAUseSeparateProcess=yes
OutputDir={#OutputDir}
OutputBaseFilename={#OutputName}
SetupLogging=yes
AppMutex={#MutexName}
CloseApplications=yes
CloseApplicationsFilter=*.exe,*.dll,*.jar
RestartApplications=no
UsePreviousAppDir=yes

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

; The windows say «tu», like the application. The rest of these messages are the ones a person can come across.
[Messages]
DiskSpaceMBLabel=Espace nécessaire : [mb] Mo
DiskSpaceGBLabel=Espace nécessaire : [gb] Go
StatusExtractFiles=Copie des fichiers
StatusCreateIcons=Création des raccourcis
StatusCreateRegistryEntries=Dernières vérifications
StatusSavingUninstall=Dernières vérifications
StatusRunProgram=Dernières vérifications
StatusRollback=Annulation des modifications
SetupAppRunningError=%1 est ouvert.%n%nFerme %1, puis choisis OK pour continuer, ou Annuler pour quitter.
UninstallAppRunningError=%1 est ouvert.%n%nFerme %1, puis choisis OK pour continuer, ou Annuler pour quitter.
ExitSetupMessage=DYS-fr ne sera pas installé.%n%nQuitter l'installation ?
ConfirmUninstall=Désinstaller %1 ?
BrowseDialogLabel=Choisis un dossier, puis clique sur OK.
InvalidPath=Écris un chemin complet, avec la lettre du disque. Par exemple :%n%nC:\Applications\DYS-fr
InvalidDrive=Ce disque n'existe pas, ou il n'est pas accessible. Choisis un autre dossier.
DiskSpaceWarning=Il faut au moins %1 Ko d'espace, mais ce disque n'a que %2 Ko libres.%n%nContinuer quand même ?
DirExists=Ce dossier existe déjà :%n%n%1%n%nInstaller DYS-fr dedans quand même ?
CannotContinue=L'installation ne peut pas continuer. Clique sur Annuler pour quitter.
ApplicationsFound=Ces programmes utilisent des fichiers de DYS-fr. Il vaut mieux laisser l'installation les fermer.
ApplicationsFound2=Ces programmes utilisent des fichiers de DYS-fr. Il vaut mieux laisser l'installation les fermer.
CloseApplications=&Fermer ces programmes
DontCloseApplications=&Ne pas les fermer

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#BundleDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
#ifdef TestBuild
; Read by src/dysfr/app/paths.py: its settings and its AI model stay out of the real folder.
Source: "test-data-folder.txt"; DestDir: "{app}"; DestName: "data-folder.txt"; Flags: ignoreversion
#endif
#ifdef WebView2Setup
Source: "{#WebView2Setup}"; Flags: dontcopy
#endif
; The windows: all of them for the installer, and in the folder only what the uninstaller shows.
Source: "art\*"; Excludes: "*.mjs,*.py,*.md,*.txt"; Flags: dontcopy
Source: "art\*"; Excludes: "*.mjs,*.py,*.md,parcel.png,folder.png,monitor.png,ready.png"; DestDir: "{app}\uninstall"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#Product}"; Filename: "{app}\DYS-fr.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\{#Product}"; Filename: "{app}\DYS-fr.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\DYS-fr.exe"; Description: "{cm:LaunchProgram,{#Product}}"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent runasoriginaluser

; There is no [InstallDelete] or [UninstallDelete] over {app}: the user may have chosen a shared
; folder. The uninstaller removes what its own log lists, and an upgrade what the old
; installed-files.txt lists. Nothing else.

#include "look.iss"
#include "screens.iss"

[Code]
const
  WebView2Key = 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';
  WebView2Page = 'https://developer.microsoft.com/microsoft-edge/webview2/';

function HasWebView2(): Boolean;
var
  Version: String;
begin
  Result := (RegQueryStringValue(HKLM32, WebView2Key, 'pv', Version) or
             RegQueryStringValue(HKCU, WebView2Key, 'pv', Version))
            and (Version <> '') and (Version <> '0.0.0.0');
end;

procedure NeedWebView2();
var
  Code: Integer;
begin
  if HasWebView2() then
  begin
    Log('WebView2: present');
    Exit;
  end;
  Log('WebView2: missing');
#ifdef WebView2Setup
  ExtractTemporaryFile(ExtractFileName('{#WebView2Setup}'));
  if Exec(ExpandConstant('{tmp}\') + ExtractFileName('{#WebView2Setup}'), '/silent /install', '', SW_HIDE,
          ewWaitUntilTerminated, Code) and HasWebView2() then
    Exit;
#endif
  if WizardSilent() then
    Exit;
  if AskOrBox('Il manque un composant de Windows.', 'DYS-fr a besoin de « WebView2 ». Il est gratuit et fourni par Microsoft.',
              'Ouvrir sa page', 'Plus tard') then
    ShellExecAsOriginalUser('open', WebView2Page, '', '', SW_SHOWNORMAL, ewNoWait, Code);
end;

{ --- Version 0.1 ----------------------------------------------------------------------------- }

function OldUninstaller(): String;
begin
  Result := '';
  if RegQueryStringValue(HKLM64, '{#OldKey}', 'UninstallString', Result) then
    Result := RemoveQuotes(Result);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
  Old: String;
begin
  Result := '';
  Old := OldUninstaller();
  if Old = '' then
    Exit;
  Log('Version 0.1 found: ' + Old);
#ifndef TestBuild
  if not WizardSilent() then
    if AskOrBox('Supprimer l’ancienne version de DYS-fr ?',
                'Tes réglages et les modèles téléchargés seront conservés. Windows peut demander l’accord d’un administrateur.',
                'Supprimer', 'La garder') then
      { /KEEPDATA is an option of the 0.1 uninstaller. }
      if not ShellExec('runas', Old, '/SILENT /NORESTART /KEEPDATA', '', SW_SHOWNORMAL, ewWaitUntilTerminated, Code) then
        Log('Version 0.1 stays: the user or Windows refused');
  { Both cannot share a folder: each uninstaller would leave the other one broken. }
  if (OldUninstaller() <> '') and
     (CompareText(RemoveBackslash(ExpandConstant('{app}')), RemoveBackslash(ExtractFileDir(Old))) = 0) then
    Result := 'L''ancienne version de DYS-fr occupe ce dossier. Supprime-la, ou choisis un autre dossier.';
#endif
end;

{ --- Upgrades -------------------------------------------------------------------------------- }

{ A relative path that cannot leave the folder. }
function IsInside(const Name: String): Boolean;
begin
  Result := (Name <> '') and (Pos('..', Name) = 0) and (Pos(':', Name) = 0) and (Name[1] <> '\');
end;

{ Files that the new version no longer has would stay behind, and Python could still load them. }
procedure RemovePreviousFiles();
var
  Root, Folder: String;
  Names: TArrayOfString;
  I: Integer;
begin
  Root := ExpandConstant('{app}\');
  if not LoadStringsFromFile(Root + 'installed-files.txt', Names) then
    Exit;
  for I := 0 to GetArrayLength(Names) - 1 do
    if IsInside(Names[I]) then
    begin
      DeleteFile(Root + Names[I]);
      Folder := ExtractFileDir(Names[I]);
      { RemoveDir only removes empty folders. }
      while (Folder <> '') and RemoveDir(Root + Folder) do
        Folder := ExtractFileDir(Folder);
    end;
  Log(Format('Upgrade: %d files of the previous version removed', [GetArrayLength(Names)]));
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssInstall then
    RemovePreviousFiles();
  if CurStep = ssPostInstall then
    NeedWebView2();
end;

{ --- Uninstall: the user's data -------------------------------------------------------------- }

function WantsPurge(): Boolean;
begin
  if HasParameter('/PURGEDATA') then
    Result := True
  else if OwnWindows() then
    Result := not KeepsData()
  else if HasParameter('/KEEPDATA') or UninstallSilent() then
    Result := False
  else
    { «Non» by default: a stray Enter must not destroy a download of several GB. }
    Result := MsgBox('Effacer aussi tes données ?' + #13#10 + #13#10 + 'Tu perdras ' + PersonalData + '.',
                     mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Data: String;
begin
  { Installed for the whole computer, this folder would be the administrator's, not the user's. }
  if (CurUninstallStep <> usPostUninstall) or IsAdminInstallMode() then
    Exit;
  Data := ExpandConstant('{localappdata}\{#DataFolder}\');
  { Volatile, and never written by the user. }
  DelTree(Data + 'webview', True, True, True);
  DelTree(Data + 'logs', True, True, True);
  if WantsPurge() then
  begin
    DelTree(Data + 'models', True, True, True);
    DeleteFile(Data + 'settings.json');
    DeleteFile(Data + 'dictionary.txt');
  end;
  RemoveDir(Data);
end;
