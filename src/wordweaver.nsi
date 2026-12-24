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

; The file type .wwproj files are registered as.
!define PROGID "Wordweaver.Project"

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

; Tell Explorer that file types changed (SHCNE_ASSOCCHANGED), so icons update without signing out.
!macro RefreshFileTypes un
Function ${un}RefreshFileTypes
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
FunctionEnd
!macroend
!insertmacro RefreshFileTypes ""
!insertmacro RefreshFileTypes "un."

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

SectionEnd

; Link .wwproj files to the app, for every user. The uninstaller removes it.
Section "Open .wwproj files with Wordweaver"

  WriteRegStr HKLM "Software\Classes\${PROGID}" "" "Wordweaver Project"
  WriteRegStr HKLM "Software\Classes\${PROGID}\DefaultIcon" "" "$INSTDIR\Wordweaver.exe,0"
  WriteRegStr HKLM "Software\Classes\${PROGID}\shell\open\command" "" '"$INSTDIR\Wordweaver.exe" "%1"'

  ; List Wordweaver under "Open with", and make it the default unless another program already is.
  WriteRegStr HKLM "Software\Classes\.wwproj\OpenWithProgids" "${PROGID}" ""
  ReadRegStr $0 HKLM "Software\Classes\.wwproj" ""
  StrCmp $0 "" 0 +2
    WriteRegStr HKLM "Software\Classes\.wwproj" "" "${PROGID}"

  Call RefreshFileTypes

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

  ; Unlink .wwproj files, but leave them alone where another program has taken them over since.
  ReadRegStr $0 HKLM "Software\Classes\.wwproj" ""
  StrCmp $0 "${PROGID}" 0 +2
    DeleteRegValue HKLM "Software\Classes\.wwproj" ""
  DeleteRegValue HKLM "Software\Classes\.wwproj\OpenWithProgids" "${PROGID}"
  ; /ifempty keeps a key that still has another program's subkeys or values.
  DeleteRegKey /ifempty HKLM "Software\Classes\.wwproj\OpenWithProgids"
  DeleteRegKey /ifempty HKLM "Software\Classes\.wwproj"
  DeleteRegKey HKLM "Software\Classes\${PROGID}"
  Call un.RefreshFileTypes

  ; Remove files and uninstaller
  Delete $INSTDIR\Wordweaver.exe
  Delete $INSTDIR\uninstall.exe

  ; Remove shortcuts, if any
  Delete "$SMPROGRAMS\Wordweaver\*.lnk"

  ; Remove directories
  RMDir "$SMPROGRAMS\Wordweaver"
  RMDir "$INSTDIR"

SectionEnd
