; Installateur J.A.R.V.I.S (Inno Setup 6) — compilation : construire.bat
; Le programme s'installe pour l'utilisateur courant (aucun droit administrateur), puis l'installateur
; crée l'environnement Python (venv) et installe les dépendances. Le raccourci lance pythonw.exe :
; aucune console, seulement l'interface de JARVIS.
#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
AppId={{5B1E5A0C-7C1B-4C0B-9A6E-2F3A1D7E9B41}
AppName=J.A.R.V.I.S
AppVersion={#Version}
AppPublisher=NeyorDEV
AppPublisherURL=https://github.com/NeyorDEV/J.A.R.V.I.S
DefaultDirName={localappdata}\Programs\JARVIS
DefaultGroupName=J.A.R.V.I.S
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=build
OutputBaseFilename=JARVIS-Setup-{#Version}
SetupIconFile=..\..\assets\jarvis_icon.ico
UninstallDisplayIcon={app}\assets\jarvis_icon.ico
LicenseFile=..\..\LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
; Anglais par défaut : la langue du système n'est pas détectée (sinon un Windows français ouvrirait l'installateur en français) ; le choix reste proposé au lancement.
LanguageDetectionMethod=none
ShowLanguageDialog=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[CustomMessages]
english.TacheIcone=Create a desktop shortcut
english.TacheGroupe=Shortcuts:
english.EtatDependances=Installing Python and dependencies (several minutes)...
english.LancerMaintenant=Launch J.A.R.V.I.S now
english.PythonTelechargement=Downloading Python 3.12...
english.PythonInstallation=Installing Python 3.12...
english.PythonIntrouvable=Python 3.12 was not found and could not be downloaded. Check your internet connection, or install Python 3.12 from python.org, then run the installer again.
english.PythonEchec=The Python 3.12 installation failed. Install it from python.org, then run the installer again.
french.TacheIcone=Créer un raccourci sur le Bureau
french.TacheGroupe=Raccourcis :
french.EtatDependances=Installation de Python et des dépendances (plusieurs minutes)...
french.LancerMaintenant=Lancer J.A.R.V.I.S maintenant
french.PythonTelechargement=Téléchargement de Python 3.12...
french.PythonInstallation=Installation de Python 3.12...
french.PythonIntrouvable=Python 3.12 est introuvable et n'a pas pu être téléchargé. Vérifiez la connexion internet, ou installez Python 3.12 depuis python.org puis relancez l'installation.
french.PythonEchec=L'installation de Python 3.12 a échoué. Installez-le depuis python.org puis relancez l'installation.

[Tasks]
Name: "icone"; Description: "{cm:TacheIcone}"; GroupDescription: "{cm:TacheGroupe}"

[Files]
Source: "build\stage\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\J.A.R.V.I.S"; Filename: "{app}\venv\Scripts\pythonw.exe"; Parameters: """{app}\main.py"""; WorkingDir: "{app}"; IconFilename: "{app}\assets\jarvis_icon.ico"
Name: "{autodesktop}\J.A.R.V.I.S"; Filename: "{app}\venv\Scripts\pythonw.exe"; Parameters: """{app}\main.py"""; WorkingDir: "{app}"; IconFilename: "{app}\assets\jarvis_icon.ico"; Tasks: icone

[Run]
; Installation de l'environnement Python et des dépendances (plusieurs minutes, connexion internet requise)
Filename: "{app}\tools\_setup\dependances.bat"; WorkingDir: "{app}"; Flags: runhidden waituntilterminated; StatusMsg: "{cm:EtatDependances}"
Filename: "{app}\venv\Scripts\pythonw.exe"; Parameters: """{app}\main.py"""; WorkingDir: "{app}"; Description: "{cm:LancerMaintenant}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Le venv a été créé après l'installation : l'installateur ne le connaît pas. Les données de
; l'utilisateur (data\, .env, config\) sont volontairement conservées.
Type: filesandordirs; Name: "{app}\venv"
Type: filesandordirs; Name: "{app}\__pycache__"

[Code]
const
  PythonUrl = 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe';

function Python312Present(): Boolean;
var
  Code: Integer;
begin
  Result := (Exec('cmd.exe', '/c py -3.12 --version', '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0))
    or FileExists(ExpandConstant('{localappdata}\Programs\Python\Python312\python.exe'));
end;

// Python 3.12 est exigé par les paquets épinglés (3.13 : plus d'audioop) : on l'installe s'il manque.
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
  Fichier: String;
begin
  Result := '';
  if Python312Present() then Exit;
  Fichier := ExpandConstant('{tmp}\python-3.12.10-amd64.exe');
  WizardForm.StatusLabel.Caption := CustomMessage('PythonTelechargement');
  if not Exec('powershell.exe', '-NoProfile -Command "try { Invoke-WebRequest -Uri ''' + PythonUrl + ''' -OutFile ''' + Fichier + ''' -UseBasicParsing } catch { exit 1 }"',
              '', SW_HIDE, ewWaitUntilTerminated, Code) or (Code <> 0) or not FileExists(Fichier) then
  begin
    Result := CustomMessage('PythonIntrouvable');
    Exit;
  end;
  WizardForm.StatusLabel.Caption := CustomMessage('PythonInstallation');
  Exec(Fichier, '/quiet InstallAllUsers=0 Include_launcher=1 PrependPath=0 Include_test=0', '', SW_HIDE, ewWaitUntilTerminated, Code);
  if not Python312Present() then
    Result := CustomMessage('PythonEchec');
end;

// Fichier .env de départ (les clés se renseignent ensuite dans Paramètres, ou en éditant ce fichier)
// et langue de départ de JARVIS : celle choisie dans l'installateur (anglais par défaut), sans toucher à une configuration existante
procedure CurStepChanged(CurStep: TSetupStep);
var
  Env, Config, Langue: String;
begin
  if CurStep = ssPostInstall then
  begin
    Config := ExpandConstant('{app}\jarvis_config.json');
    if not FileExists(Config) then
    begin
      if ActiveLanguage = 'french' then Langue := 'fr' else Langue := 'en';
      SaveStringToFile(Config, '{"langue": "' + Langue + '"}', False);
    end;
    Env := ExpandConstant('{app}\.env');
    if not FileExists(Env) then
      SaveStringToFile(Env,
        'GEMINI_API_KEY=VOTRE_CLE_ICI' + #13#10 + 'GROQ_API_KEY=VOTRE_CLE_ICI' + #13#10 +
        'ANTHROPIC_API_KEY=VOTRE_CLE_ICI' + #13#10 + 'MISTRAL_API_KEY=VOTRE_CLE_ICI' + #13#10 +
        'OPENAI_API_KEY=VOTRE_CLE_ICI' + #13#10 + 'YOUTUBE_API_KEY=VOTRE_CLE_ICI' + #13#10 +
        'XAI_API_KEY=VOTRE_CLE_ICI' + #13#10 + 'SERPAPI_API_KEY=VOTRE_CLE_ICI' + #13#10, False);
  end;
end;
