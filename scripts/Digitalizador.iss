[Setup]
AppId=Digitalizador.CooperativaTalanga
AppName=Digitalizador
AppVersion=1.1.0
DefaultDirName={localappdata}\Programs\Digitalizador
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
OutputDir=..\dist\instalador
OutputBaseFilename=Instalar-Digitalizador
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "escritorio"; Description: "Crear un acceso directo en el escritorio"; Flags: unchecked

[Files]
Source: "..\dist\paquete\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\Digitalizador"; Filename: "{app}\Digitalizador.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\Digitalizador"; Filename: "{app}\Digitalizador.exe"; WorkingDir: "{app}"; Tasks: escritorio

[Run]
Filename: "{app}\Digitalizador.exe"; Description: "Abrir Digitalizador"; Flags: nowait postinstall skipifsilent
