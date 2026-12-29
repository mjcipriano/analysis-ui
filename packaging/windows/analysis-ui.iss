; Inno Setup script of the Analysis UI installers for Windows.
;
;   iscc /DAppVersion=0.8.1 /DSourceDir=C:\path\to\dist\analysis-ui /DOutputDir=C:\path\to\artifacts /DEdition=Full packaging\windows\analysis-ui.iss
;
; Edition "Full": SourceDir contains R\ (R for Windows with the packages the app uses) -> works completely out of the box.
; Edition "Lite": no R; the app uses an R that is installed on the computer, or runs without the R-only features.
; Per-user installation by default (no administrator rights needed); "install for all users" can be chosen in the dialog.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\..\dist\analysis-ui"
#endif
#ifndef OutputDir
  #define OutputDir "..\..\artifacts"
#endif
#ifndef Edition
  #define Edition "Lite"
#endif

#if Edition == "Full"
  #if !FileExists(SourceDir + "\R\bin\Rscript.exe")
    #error The Full edition needs R in SourceDir\R (run packaging\windows\prepare_r.ps1 and copy it there)
  #endif
  #if !FileExists(SourceDir + "\R\COPYING")
    #error R's licence file (R\COPYING) is missing
  #endif
#endif

[Setup]
AppId={{6F1B0C52-7C0E-4D0B-9A53-2A7E7B0A8F41}
AppName=Analysis UI
AppVersion={#AppVersion}
AppVerName=Analysis UI {#AppVersion}
AppPublisher=Analysis UI contributors
AppPublisherURL=https://github.com/mjcipriano/analysis-ui
AppSupportURL=https://github.com/mjcipriano/analysis-ui/issues
DefaultDirName={autopf}\Analysis UI
DefaultGroupName=Analysis UI
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#OutputDir}
OutputBaseFilename=AnalysisUI-{#AppVersion}-Windows-{#Edition}-Setup
SetupIconFile=..\icon.ico
UninstallDisplayIcon={app}\analysis-ui.exe
UninstallDisplayName=Analysis UI {#AppVersion}
WizardStyle=modern
Compression=lzma2/normal
SolidCompression=yes
LZMAUseSeparateProcess=yes
LZMANumBlockThreads=4
LicenseFile={#SourceDir}\_internal\LICENSE
InfoBeforeFile={#SourceDir}\_internal\THIRD-PARTY-NOTICES.txt
ChangesAssociations=yes
CloseApplications=yes
VersionInfoVersion={#AppVersion}.0
VersionInfoDescription=Analysis UI {#Edition} setup

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "associate"; Description: "Open Analysis UI project files (.aui) with Analysis UI, and offer it for .aui.json files"; GroupDescription: "File types:"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Analysis UI"; Filename: "{app}\analysis-ui.exe"; WorkingDir: "{app}"
#if Edition != "Full"
Name: "{group}\Install R packages for Analysis UI"; Filename: "{app}\analysis-ui-console.exe"; Parameters: "--install-r-packages"; WorkingDir: "{app}"; Comment: "Needs R (https://cran.r-project.org). Adds the R analyses and ggplot2 graphs."
#endif
Name: "{group}\{cm:UninstallProgram,Analysis UI}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Analysis UI"; Filename: "{app}\analysis-ui.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Registry]
; ".aui" projects open with the app. Project files are normally saved as "<name>.aui.json": Windows only looks at
; the last extension (.json), which must stay with the user's JSON program, so the app is only added to the
; "Open with" list of .json files.
Root: HKA; Subkey: "Software\Classes\.aui"; ValueType: string; ValueName: ""; ValueData: "AnalysisUI.Project"; Flags: uninsdeletevalue; Tasks: associate
Root: HKA; Subkey: "Software\Classes\AnalysisUI.Project"; ValueType: string; ValueName: ""; ValueData: "Analysis UI project"; Flags: uninsdeletekey; Tasks: associate
Root: HKA; Subkey: "Software\Classes\AnalysisUI.Project\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\analysis-ui.exe,0"; Tasks: associate
Root: HKA; Subkey: "Software\Classes\AnalysisUI.Project\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\analysis-ui.exe"" --open ""%1"""; Tasks: associate
Root: HKA; Subkey: "Software\Classes\.json\OpenWithProgids"; ValueType: string; ValueName: "AnalysisUI.Project"; ValueData: ""; Flags: uninsdeletevalue; Tasks: associate
Root: HKA; Subkey: "Software\Classes\Applications\analysis-ui.exe"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "Analysis UI"; Flags: uninsdeletekey; Tasks: associate
Root: HKA; Subkey: "Software\Classes\Applications\analysis-ui.exe\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\analysis-ui.exe"" --open ""%1"""; Tasks: associate
Root: HKA; Subkey: "Software\Classes\Applications\analysis-ui.exe\SupportedTypes"; ValueType: string; ValueName: ".aui"; ValueData: ""; Tasks: associate
Root: HKA; Subkey: "Software\Classes\Applications\analysis-ui.exe\SupportedTypes"; ValueType: string; ValueName: ".json"; ValueData: ""; Tasks: associate

[Run]
Filename: "{app}\analysis-ui.exe"; Description: "{cm:LaunchProgram,Analysis UI}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; "Connect to Claude": take the entry that starts this installation out of Claude Desktop's configuration again
Filename: "{app}\analysis-ui-console.exe"; Parameters: "--disconnect-claude"; Flags: runhidden skipifdoesntexist; RunOnceId: "DisconnectClaude"

[UninstallDelete]
; compiled caches that Python or R may have written into the application folder
Type: filesandordirs; Name: "{app}\_internal\__pycache__"
