[Setup]
AppId={{8F3B9C2A-4D1E-4A7B-9C5D-2E8F1A6B3C90}
AppName=SmartSort IA
AppVersion=1.1.0
AppPublisher=Ovila Contant
DefaultDirName={localappdata}\Programs\SmartSort IA
DefaultGroupName=SmartSort IA
PrivilegesRequired=lowest
OutputDir=Output_Installer
OutputBaseFilename=SmartSort_IA_Setup
SetupIconFile=app_icon.ico
UninstallDisplayIcon={app}\SmartSort_IA.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "Créer une icône sur le Bureau"; GroupDescription: "Raccourcis :"
Name: "startupicon"; Description: "Lancer SmartSort IA au démarrage de Windows"; GroupDescription: "Démarrage :"; Flags: unchecked

[Files]
Source: "dist\SmartSort_IA\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "modele_random_forest.sav"; DestDir: "{app}"; Flags: ignoreversion
Source: "scaler_standard.sav"; DestDir: "{app}"; Flags: ignoreversion
Source: "encoder_extension.sav"; DestDir: "{app}"; Flags: ignoreversion
Source: "app_icon.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\SmartSort IA"; Filename: "{app}\SmartSort_IA.exe"
Name: "{group}\Désinstaller SmartSort IA"; Filename: "{uninstallexe}"
Name: "{autodesktop}\SmartSort IA"; Filename: "{app}\SmartSort_IA.exe"; Tasks: desktopicon
Name: "{userstartup}\SmartSort IA"; Filename: "{app}\SmartSort_IA.exe"; Tasks: startupicon

[Run]
Filename: "{app}\SmartSort_IA.exe"; Description: "Lancer SmartSort IA maintenant"; Flags: nowait postinstall skipifsilent