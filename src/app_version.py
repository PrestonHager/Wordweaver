# app_version.py
#
# Wordweaver's version, from the repository's one VERSION file. This doesn't import Qt, so wwapi and the exports can use it too.

from pathlib import Path

def read_version(modules: Path) -> str:
    """
    Read the version that goes with the app's modules.

    :param modules: Path: The folder the app's modules are in.
    :return: str: The version, like "0.1.0".
    :raises FileNotFoundError: If the app was packaged without its VERSION file.
    """
    # The wheel, PyInstaller builds and the Nix package put the file next to the modules. From source it's one folder up, at the repository root.
    for folder in (modules, modules.parent):
        if (folder / "VERSION").is_file():
            return (folder / "VERSION").read_text(encoding="utf-8").strip()
    raise FileNotFoundError(f"Wordweaver's VERSION file isn't in {modules} or the folder above it")

VERSION = read_version(Path(__file__).resolve().parent)

__all__ = ["VERSION", "read_version"]
