; wordweaver.nsi
;--------------------------------

; Paths are from the repository root. Run this there, after PyInstaller has built dist\Wordweaver.exe:
;   makensis /NOCD /DVERSION=0.1.0 /DNUMERIC_VERSION=0.1.0 src/wordweaver.nsi
; The release workflow passes the version from the VERSION file, like 0.1.0 or 0.2.0-beta, and NUMERIC_VERSION, the same
; without any -suffix (0.2.0), since VIProductVersion and FileVersion only take numbers.
!ifndef VERSION
  !define VERSION "0.0.0"
!endif
!ifndef NUMERIC_VERSION
  !define NUMERIC_VERSION "${VERSION}"
!endif

; The name of the installer
Name "Wordweaver ${VERSION}"

; The file to write
OutFile "dist\Wordweaver-${VERSION}-windows-x86_64-setup.exe"

; Request application privileges for Windows Vista and higher
RequestExecutionLevel admin

; Build Unicode installer
Unicode True

; The default installation directory. Wordweaver.exe is a 64-bit program.
InstallDir $PROGRAMFILES64\Wordweaver

; Registry key to check for directory (so if you install again, it will
; overwrite the old one automatically)
InstallDirRegKey HKLM "Software\Wordweaver" "Install_Dir"

; The installer's own file details, which Windows shows in its Properties.
VIProductVersion "${NUMERIC_VERSION}.0"
VIAddVersionKey "ProductName" "Wordweaver"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileVersion" "${NUMERIC_VERSION}"
VIAddVersionKey "FileDescription" "Wordweaver ${VERSION} Setup"
VIAddVersionKey "CompanyName" "Preston Hager"
VIAddVersionKey "LegalCopyright" "Preston Hager, GPL v3"

;--------------------------------

; Pages

Page components
Page directory
Page instfiles

UninstPage uninstConfirm
UninstPage instfiles

;--------------------------------

; The installer runs as an administrator, so put the shortcuts in the Start menu for every user, where the uninstaller removes them.
Function .onInit
  SetShellVarContext all
FunctionEnd

Function un.onInit
  SetShellVarContext all
FunctionEnd

; The stuff to install
Section "Wordweaver (required)"

  SectionIn RO

  ; Set output path to the installation directory.
  SetOutPath $INSTDIR

  ; Put file there
  File "dist\Wordweaver.exe"

  ; Write the installation path into the registry
  WriteRegStr HKLM "SOFTWARE\Wordweaver" "Install_Dir" "$INSTDIR"

  ; Write the uninstall keys for Windows
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Wordweaver" "DisplayName" "Wordweaver"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Wordweaver" "DisplayVersion" "${VERSION}"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Wordweaver" "DisplayIcon" '"$INSTDIR\Wordweaver.exe"'
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Wordweaver" "Publisher" "Preston Hager"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Wordweaver" "URLInfoAbout" "https://github.com/PrestonHager/Wordweaver"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Wordweaver" "InstallLocation" "$INSTDIR"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Wordweaver" "UninstallString" '"$INSTDIR\uninstall.exe"'
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Wordweaver" "NoModify" 1
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Wordweaver" "NoRepair" 1
  WriteUninstaller "$INSTDIR\uninstall.exe"

  ; No .wwproj file association yet: src/main.py doesn't open a file passed on the command line,
  ; so double-clicking a Project would only start the app. Add one (and remove it in the uninstaller) once main.py does.

SectionEnd

; Optional section (can be disabled by the user)
Section "Start Menu Shortcuts"

  CreateDirectory "$SMPROGRAMS\Wordweaver"
  CreateShortcut "$SMPROGRAMS\Wordweaver\Uninstall.lnk" "$INSTDIR\uninstall.exe"
  CreateShortcut "$SMPROGRAMS\Wordweaver\Wordweaver.lnk" "$INSTDIR\Wordweaver.exe"

SectionEnd

;--------------------------------

; Uninstaller

Section "Uninstall"

  ; Remove registry keys
  DeleteRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Wordweaver"
  DeleteRegKey HKLM "SOFTWARE\Wordweaver"

  ; Remove files and uninstaller
  Delete $INSTDIR\Wordweaver.exe
  Delete $INSTDIR\uninstall.exe

  ; Remove shortcuts, if any
  Delete "$SMPROGRAMS\Wordweaver\*.lnk"

  ; Remove directories
  RMDir "$SMPROGRAMS\Wordweaver"
  RMDir "$INSTDIR"

SectionEnd
