# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

import sys
from pathlib import Path

VERSION = Path('VERSION').read_text(encoding='utf-8').strip()

sys.path.insert(0, 'src')
from updater import read_public_key, sparkle_version
# What updates are signed with (agent-docs/releasing.md). Without it, the app only links to a newer version.
UPDATE_KEY = read_public_key(Path('packaging'))
if UPDATE_KEY is None:
    print("packaging/update-public-key.txt has no key, so this build can't update itself.")

datas = [('src/icons/', 'icons/'), ('VERSION', '.'), ('src/default.wwproj', '.'), ('src/concept_lists/', 'concept_lists/'), ('src/translation_texts/', 'translation_texts/'), ('src/sound_change_catalog.json', '.'), ('src/fonts/', 'fonts/')]
datas += collect_data_files('ipa3')
# wn reads its schema and download index from package files when you first search for a sense.
datas += collect_data_files('wn')
# Font export (font_export.py) is only imported once a font is exported, and fontTools loads each font table's module by name.
hiddenimports = ['font_export', 'pathops'] + collect_submodules('fontTools.ttLib.tables')
# PDF exports (pdf_document.py) only load ReportLab once a PDF is exported, and ReportLab reads some of its own data files.
hiddenimports += ['dictionary_export', 'pdf_document', 'exports']
datas += collect_data_files('reportlab')
if UPDATE_KEY is not None:
    datas += [('packaging/update-public-key.txt', '.')]
# packaging/fetch_updater.py downloads this. The macOS and Linux updaters go in later, in packaging/macos/ and packaging/linux/,
# since PyInstaller would take them apart.
WINSPARKLE = Path('build/updater/WinSparkle.dll')
binaries = [(str(WINSPARKLE), '.')] if sys.platform == 'win32' and WINSPARKLE.exists() else []


a = Analysis(
    ['src/main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

# Windows gets one Wordweaver.exe, which the NSIS installer copies.
# Linux and macOS get a folder (dist/Wordweaver/), which the AppImage and Wordweaver.app wrap.
# A folder starts faster, since nothing is unpacked to a temporary folder on each launch, and each file in it can be code signed.
ONEFILE = sys.platform == 'win32'

version_info = None
if sys.platform == 'win32':
    from PyInstaller.utils.win32.versioninfo import FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo
    # Windows shows these in the file's Properties, and SignPath only signs it if the name and version are right (packaging/windows/).
    # The numeric version leaves out a suffix like -beta. The installer's own are in src/wordweaver.nsi.
    numeric = tuple(int(part) for part in VERSION.split('-')[0].split('.')) + (0,)
    version_info = VSVersionInfo(
        ffi=FixedFileInfo(filevers=numeric, prodvers=numeric),
        kids=[
            StringFileInfo([StringTable('040904B0', [
                StringStruct('CompanyName', 'Preston Hager'),
                StringStruct('FileDescription', 'Wordweaver'),
                StringStruct('FileVersion', '.'.join(map(str, numeric[:3]))),
                StringStruct('LegalCopyright', 'Preston Hager, GPL v3'),
                StringStruct('OriginalFilename', 'Wordweaver.exe'),
                StringStruct('ProductName', 'Wordweaver'),
                StringStruct('ProductVersion', VERSION),
            ])]),
            VarFileInfo([VarStruct('Translation', [0x0409, 1200])]),
        ],
    )

exe = EXE(
    pyz,
    a.scripts,
    *([a.binaries, a.datas] if ONEFILE else []),
    [],
    exclude_binaries=not ONEFILE,
    name='Wordweaver',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=['WinSparkle.dll'],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    # The release workflow signs the app afterwards, when it has the certificates (agent-docs/releasing.md).
    codesign_identity=None,
    entitlements_file=None,
    icon=['src/icons/wordweaver.ico'],
    version=version_info,
)

if not ONEFILE:
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=True,
        upx_exclude=[],
        name='Wordweaver',
    )

if sys.platform == 'darwin':
    app = BUNDLE(
        coll,
        name='Wordweaver.app',
        icon='src/icons/wordweaver.icns',
        bundle_identifier='com.prestonhager.wordweaver',
        info_plist={
            'CFBundleName': 'Wordweaver',
            'CFBundleDisplayName': 'Wordweaver',
            'CFBundleShortVersionString': VERSION,
            'CFBundleVersion': sparkle_version(VERSION),
            # Sparkle's settings. The app decides when to check for updates (src/update_check.py), so Sparkle doesn't.
            **({'SUPublicEDKey': UPDATE_KEY} if UPDATE_KEY is not None else {}),
            'SUEnableAutomaticChecks': False,
            'SUAllowsAutomaticUpdates': True,
            'SUVerifyUpdateBeforeExtraction': True,
            'NSPrincipalClass': 'NSApplication',
            'NSAppleScriptEnabled': False,
            'NSHighResolutionCapable': True,
            # PyQt6 6.12's macOS wheel needs macOS 14 (uv.lock).
            'LSMinimumSystemVersion': '14.0',
            'CFBundleDocumentTypes': [
                {
                    'CFBundleTypeName': 'Wordweaver Project',
                    'CFBundleTypeRole': 'Editor',
                    # BUNDLE copies the app icon into Contents/Resources under its own file name.
                    'CFBundleTypeIconFile': 'wordweaver.icns',
                    'LSItemContentTypes': ['com.prestonhager.wordweaver.project'],
                    'LSHandlerRank': 'Owner',
                }
            ],
            # Declares the .wwproj file type, so Finder knows these files belong to Wordweaver.
            'UTExportedTypeDeclarations': [
                {
                    'UTTypeIdentifier': 'com.prestonhager.wordweaver.project',
                    'UTTypeDescription': 'Wordweaver Project',
                    'UTTypeConformsTo': ['public.data'],
                    'UTTypeIconFile': 'wordweaver.icns',
                    'UTTypeTagSpecification': {
                        'public.filename-extension': ['wwproj'],
                        'public.mime-type': ['application/x-wordweaver-project'],
                    },
                }
            ],
        },
    )
