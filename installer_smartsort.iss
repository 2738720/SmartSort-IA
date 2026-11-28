[Setup]
AppId={{8F3B9C2A-4D1E-4A7B-9C5D-2E8F1A6B3C90}
AppName=SmartSort IA
AppVersion=1.2.0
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
LanguageDetectionMethod=uilanguage
ShowLanguageDialog=auto

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "german"; MessagesFile: "compiler:Languages\German.isl"
Name: "portuguese"; MessagesFile: "compiler:Languages\Portuguese.isl"
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"

[CustomMessages]
english.DesktopIcon=Create a desktop shortcut
english.StartupIcon=Start SmartSort IA automatically with Windows
english.ShortcutsGroup=Shortcuts:
english.StartupGroup=Startup:
english.LaunchApp=Launch SmartSort IA now
english.UninstallApp=Uninstall SmartSort IA

french.DesktopIcon=Créer une icône sur le Bureau
french.StartupIcon=Lancer SmartSort IA au démarrage de Windows
french.ShortcutsGroup=Raccourcis :
french.StartupGroup=Démarrage :
french.LaunchApp=Lancer SmartSort IA maintenant
french.UninstallApp=Désinstaller SmartSort IA

spanish.DesktopIcon=Crear un acceso directo en el Escritorio
spanish.StartupIcon=Iniciar SmartSort IA automáticamente con Windows
spanish.ShortcutsGroup=Accesos directos:
spanish.StartupGroup=Inicio:
spanish.LaunchApp=Ejecutar SmartSort IA ahora
spanish.UninstallApp=Desinstalar SmartSort IA

german.DesktopIcon=Desktop-Verknüpfung erstellen
german.StartupIcon=SmartSort IA beim Windows-Start automatisch starten
german.ShortcutsGroup=Verknüpfungen:
german.StartupGroup=Autostart:
german.LaunchApp=SmartSort IA jetzt starten
german.UninstallApp=SmartSort IA deinstallieren

portuguese.DesktopIcon=Criar um atalho na Área de Trabalho
portuguese.StartupIcon=Iniciar o SmartSort IA automaticamente com o Windows
portuguese.ShortcutsGroup=Atalhos:
portuguese.StartupGroup=Inicialização:
portuguese.LaunchApp=Iniciar o SmartSort IA agora
portuguese.UninstallApp=Desinstalar SmartSort IA

italian.DesktopIcon=Crea un collegamento sul Desktop
italian.StartupIcon=Avvia SmartSort IA automaticamente con Windows
italian.ShortcutsGroup=Collegamenti:
italian.StartupGroup=Avvio automatico:
italian.LaunchApp=Avvia SmartSort IA ora
italian.UninstallApp=Disinstalla SmartSort IA

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopIcon}"; GroupDescription: "{cm:ShortcutsGroup}"
Name: "startupicon"; Description: "{cm:StartupIcon}"; GroupDescription: "{cm:StartupGroup}"; Flags: unchecked

[Files]
Source: "dist\SmartSort_IA\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "modele_random_forest.sav"; DestDir: "{app}"; Flags: ignoreversion
Source: "scaler_standard.sav"; DestDir: "{app}"; Flags: ignoreversion
Source: "encoder_extension.sav"; DestDir: "{app}"; Flags: ignoreversion
Source: "app_icon.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\SmartSort IA"; Filename: "{app}\SmartSort_IA.exe"
Name: "{group}\{cm:UninstallApp}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\SmartSort IA"; Filename: "{app}\SmartSort_IA.exe"; Tasks: desktopicon
Name: "{userstartup}\SmartSort IA"; Filename: "{app}\SmartSort_IA.exe"; Tasks: startupicon

[Run]
Filename: "{app}\SmartSort_IA.exe"; Description: "{cm:LaunchApp}"; Flags: nowait postinstall skipifsilent