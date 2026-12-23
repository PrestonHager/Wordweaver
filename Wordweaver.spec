# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

from pathlib import Path

VERSION = Path('VERSION').read_text(encoding='utf-8').strip()

datas = [('src/icons/', 'icons/'), ('VERSION', '.'), ('src/default.wwproj', '.'), ('src/concept_lists/', 'concept_lists/'), ('src/translation_texts/', 'translation_texts/'), ('src/sound_change_catalog.json', '.'), ('src/fonts/', 'fonts/')]
datas += collect_data_files('ipa3')
# wn reads its schema and download index from package files when you first search for a sense.
datas += collect_data_files('wn')
# Font export (font_export.py) is only imported once a font is exported, and fontTools loads each font table's module by name.
hiddenimports = ['font_export', 'pathops'] + collect_submodules('fontTools.ttLib.tables')
# PDF exports (pdf_document.py) only load ReportLab once a PDF is exported, and ReportLab reads some of its own data files.
hiddenimports += ['dictionary_export', 'pdf_document', 'exports']
datas += collect_data_files('reportlab')


a = Analysis(
    ['src/main.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Wordweaver',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['src/icons/wordweaver.ico'],
)

# NOTE: The .app bundle is experimental code and may not work as expected
app = BUNDLE(
    exe,
    name='Wordweaver.app',
    icon='src/icons/wordweaver.icns',
    bundle_identifier='com.prestonhager.wordweaver',
    info_plist={
        'CFBundleShortVersionString': VERSION,
        'CFBundleVersion': VERSION,
        'NSPrincipalClass': 'NSApplication',
        'NSAppleScriptEnabled': False,
        'CFBundleDocumentTypes': [
            {
                'CFBundleTypeName': 'Wordweaver Project',
                'CFBundleTypeIconFile': 'src/icons/wordweaver.ico',
                'LSItemContentTypes': ['com.prestonhager.wordweaver.wordweaverproject'],
                'LSHandlerRank': 'Owner',
            }
        ]
    },
)
