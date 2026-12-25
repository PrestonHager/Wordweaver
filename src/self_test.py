# self_test.py
#
# `Wordweaver --self-test` checks that this copy of the app has everything it needs, and exits with 0 or 1 (#348).
# The release builds run it (packaging/smoke_test.py), since PyInstaller can leave out a module or data file that's only
# loaded on demand, and then the app starts fine but an export fails.
#
# It never shows a window, and nothing it does reaches the user's settings, cache or Projects, or the network:
# `isolate` points all of those at a temporary folder before any of the app's modules are imported. So main.py calls it before
# its own imports, and this module only imports the app's modules inside functions.
# That also lets it report an import that fails. A windowed Windows build would show it in a dialog and wait there.

import importlib
import os
import sys
import tempfile
import traceback
from collections.abc import Callable
from pathlib import Path

# Modules that are only imported once something needs them, which PyInstaller can miss.
ON_DEMAND_MODULES = ["font_export", "dictionary_export", "pdf_document", "interlinear_pdf", "exports", "pathops", "reportlab.pdfgen.canvas",
                     "fontTools.ttLib.tables._g_l_y_f", "wn", "wn.ili"]

# And the ones that install updates, which are different on each OS.
ON_DEMAND_MODULES += {"win32": ["updater_windows"], "darwin": ["updater_macos"],
                      "linux": ["updater_linux", "cryptography.hazmat.primitives.asymmetric.ed25519"]}.get(sys.platform, [])

def isolate(folder: Path):
    """Keep this process away from the user's files, settings and screen, by using `folder` instead.

    It changes platformdirs and Qt's settings for the whole process, so only call it before importing the app's modules.
    """
    # Qt's offscreen platform never opens a window, and works without a screen.
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["WN_DATA_DIR"] = str(folder / "wordnet")

    import platformdirs

    def folder_for(name: str) -> Callable[..., Path]:
        def path(*args, **kwargs) -> Path:
            (folder / name).mkdir(exist_ok=True)
            return folder / name
        return path

    for name in ("cache", "log", "data"):
        setattr(platformdirs, f"user_{name}_path", folder_for(name))

    # The app's settings are in the registry on Windows, which QSettings.setPath can't move, so every QSettings is a file here.
    from PyQt6 import QtCore

    class TemporarySettings(QtCore.QSettings):
        def __init__(self, *args, **kwargs):
            super().__init__(str(folder / "settings.ini"), QtCore.QSettings.Format.IniFormat)

    setattr(QtCore, "QSettings", TemporarySettings)

def _import_modules(folder: Path):
    for name in ON_DEMAND_MODULES:
        importlib.import_module(name)

def _read_data_files(folder: Path):
    from concepticon import concept_lists
    from seed_texts import seed_texts
    from senses import WordNetSenses
    from sound_change_catalog import catalog
    for what, found in (("concept lists", concept_lists()), ("translation texts", seed_texts()), ("sound changes", catalog())):
        if not found:
            raise RuntimeError(f"There are no {what}")
    # This makes an empty database from wn's schema file, without downloading a wordnet.
    WordNetSenses(data_dir=folder / "wordnet").is_downloaded()

def _open_default_project(folder: Path):
    # Building the window loads every page, icon and font. It's never shown, and never closed either, since closing saves the last Project.
    from PyQt6.QtWidgets import QApplication
    from main import App
    from theme import theme
    app = QApplication.instance() or QApplication(["wordweaver"])
    assert isinstance(app, QApplication)
    theme.apply(app)
    window = App(_default_project())
    window.deleteLater()

def _default_project():
    from wordweaver_project import Project
    return Project.load(Path(__file__).parent / "default.wwproj")

def _export(folder: Path):
    # The default Project has no words or Scripts, so give it one of each, or the exports would leave out most of their work.
    from exports import export_dictionary_pdf
    from fontTools.ttLib import TTFont
    from glyphs import Contour, Outline, Point
    project = _default_project()
    language = project.languages[0]
    script = project.scripts.add("Self Test")
    grapheme = script.add_grapheme("a", "a")
    project.glyphs.set_outline(grapheme, Outline((Contour((Point(100, 0), Point(100, 500), Point(400, 500), Point(400, 0))),)))
    language.orthographies.add("Self Test", script)
    language.lexicon.add("a", ["test"])

    # First the font, read back with every table loaded.
    font_file, _ = project.export_font(script).write(folder / "font.ttf")
    with TTFont(font_file) as font:
        for tag in font.keys():
            font[tag]
        if ord("a") not in (font.getBestCmap() or {}):
            raise RuntimeError("The exported font doesn't have its Grapheme")

    # Then the PDFs, which embed the IPA font, and the dictionary the Script's font too.
    dictionary_file = folder / "dictionary.pdf"
    export_dictionary_pdf(project, language, dictionary_file)
    for name, pdf in (("dictionary", dictionary_file.read_bytes()), ("Grammar Sketch", project.export_grammar_sketch_pdf(language))):
        if not (pdf.startswith(b"%PDF-") and b"%%EOF" in pdf[-1024:]):
            raise RuntimeError(f"The exported {name} isn't a whole PDF")

def _load_updater(folder: Path):
    # Only a build has the libraries that install updates. This loads each one, and does nothing with it that lasts.
    bundle = Path(getattr(sys, "_MEIPASS", ""))
    if not getattr(sys, "frozen", False):
        return
    if sys.platform == "win32":
        import base64
        import ctypes
        key = base64.b64encode(bytes(32))
        if ctypes.CDLL(str(bundle / "WinSparkle.dll")).win_sparkle_set_eddsa_public_key(key) != 1:
            raise RuntimeError("WinSparkle doesn't work")
    elif sys.platform == "darwin":
        from updater_macos import load_controller
        if load_controller(None, start=False).updater() is None:
            raise RuntimeError("Sparkle doesn't work")
    elif "APPIMAGE" in os.environ:
        import subprocess
        from updater_linux import clean_environment
        subprocess.run([str(bundle / "appimageupdatetool" / "usr" / "bin" / "appimageupdatetool"), "--version"], env=clean_environment(), check=True)

STEPS: list[tuple[str, Callable[[Path], None]]] = [
    ("import the modules loaded on demand", _import_modules),
    ("read the bundled data files", _read_data_files),
    ("open the default Project", _open_default_project),
    ("export a font and PDFs", _export),
    ("load the updater", _load_updater),
]

def _say(text: str):
    # A windowed Windows build has no output unless it's started with one, and one that can't print every character shouldn't fail the test.
    if sys.stdout is not None:
        print(text.encode("ascii", "backslashreplace").decode("ascii"), flush=True)

def run_steps(folder: Path) -> int:
    """Run every step, saying how each went, and return the exit code. Never raises."""
    failed = 0
    for name, step in STEPS:
        # Not only Exception, so a module that calls sys.exit() can't end the test early with a 0.
        try:
            step(folder)
        except BaseException:
            failed += 1
            _say(f"FAILED to {name}:\n{traceback.format_exc()}")
        else:
            _say(f"ok: {name}")
    return 1 if failed else 0

def run_self_test() -> int:
    """Check this copy of the app and return the exit code: 0 if everything works, or 1. Only call it in a process of its own."""
    try:
        with tempfile.TemporaryDirectory(prefix="wordweaver-self-test-", ignore_cleanup_errors=True) as temp:
            isolate(Path(temp))
            try:
                return run_steps(Path(temp))
            finally:
                _close_database()
    except BaseException:
        _say(f"FAILED:\n{traceback.format_exc()}")
        return 1

def _close_database():
    # Windows can't delete the temporary folder while wn has its database open.
    wn_db = sys.modules.get("wn._db")
    if wn_db is not None:
        wn_db.clear_connections()

__all__ = ["isolate", "run_self_test"]
