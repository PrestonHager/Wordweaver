"""Check a PyInstaller build of Wordweaver before it ships.

The build workflow runs this on each OS with the project's Python (`uv run python packaging/smoke_test.py ...`),
since it reads the bundle with PyInstaller's own archive reader.

    smoke_test.py contents <executable> [<data folder>]
        Fail if a module or data file the app loads on demand is missing from the bundle.
        These are the ones PyInstaller can't find by itself: the PDF and font exports, and the data files they and the pages read.
        A one-file build (Windows) keeps them inside the executable; a folder build (Linux, macOS) keeps the data files in <data folder>.

    smoke_test.py run [--gui SECONDS] -- <command> [<args>...]
        Run `<command> --self-test` (src/self_test.py), and fail unless it exits with 0. It imports the modules loaded on demand,
        opens the default Project, and exports a font and PDFs, without a window, the network, or the user's files.
        With --gui, also start the app with Qt's offscreen platform and fail if it exits within SECONDS.
"""

import argparse
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from PyInstaller.archive.readers import pkg_archive_contents

# self_test.py only imports the standard library until it runs, so this doesn't load the app.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from self_test import ON_DEMAND_MODULES

# The modules src/ imports inside functions, which PyInstaller can miss.
# `main` is here as well as being the script the build starts, because the self test imports it.
MODULES = [*ON_DEMAND_MODULES, "self_test", "main"]

# A one-file build on a slow runner takes a while to unpack itself and import everything.
SELF_TEST_SECONDS = 300

# Data files the app reads at run time, from Wordweaver.spec's datas.
DATA = [
    "VERSION",
    "default.wwproj",
    "sound_change_catalog.json",
    "icons/wordweaver.ico",
    "icons/lucide",
    "concept_lists",
    "translation_texts",
    "fonts",
    "ipa3",
    "wn",
    "reportlab/fonts",
]


def check_contents(executable: Path, data_folder: Path | None) -> list[str]:
    contents = set(pkg_archive_contents(str(executable)))
    # The PKG lists data files by path ("icons/wordweaver.ico"), so a folder counts if any file is in it.
    prefixes = {name.replace("\\", "/") for name in contents}
    missing = [f"module {name}" for name in MODULES if name not in contents]
    for name in DATA:
        in_archive = name in prefixes or any(p.startswith(name + "/") for p in prefixes)
        on_disk = data_folder is not None and (data_folder / name).exists()
        if not (in_archive or on_disk):
            missing.append(f"data file {name}")
    return missing


def run_app(command: list[str], timeout: float) -> tuple[int | None, str]:
    """Run the app until it exits or `timeout` passes, then stop it and everything it started.

    The output goes to a file rather than a pipe, because a launcher like the AppImage runtime can leave a child holding a pipe open.
    Returns the exit code, or None if the app was still running, and its output.
    """
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as output:
        process = subprocess.Popen(command, env=env, stdout=output, stderr=subprocess.STDOUT, start_new_session=os.name == "posix")
        try:
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            code = None
        if os.name == "posix":
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        elif code is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
        process.wait()
        output.seek(0)
        return code, output.read()


def run(command: list[str], gui_seconds: float | None) -> list[str]:
    problems = []
    # Windows doesn't always start a relative path with forward slashes, like dist/Wordweaver.exe.
    if Path(command[0]).exists():
        command = [str(Path(command[0]).absolute()), *command[1:]]
    code, output = run_app(command + ["--self-test"], SELF_TEST_SECONDS)
    print(output)
    if code is None:
        # A windowed Windows build shows a dialog and waits when it fails before the self test starts.
        problems.append(f"`--self-test` didn't exit within {SELF_TEST_SECONDS} seconds:\n{output}")
    elif code != 0:
        problems.append(f"`--self-test` exited with {code}:\n{output}")
    if gui_seconds is not None:
        code, output = run_app(command, gui_seconds)
        if code is None:
            print(f"The app was still running after {gui_seconds} seconds.")
        else:
            problems.append(f"The app exited with {code} within {gui_seconds} seconds:\n{output}")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    contents = commands.add_parser("contents")
    contents.add_argument("executable", type=Path)
    contents.add_argument("data_folder", type=Path, nargs="?")
    run_parser = commands.add_parser("run")
    run_parser.add_argument("--gui", type=float, metavar="SECONDS")
    run_parser.add_argument("app", nargs=argparse.REMAINDER)
    args = parser.parse_args()

    if args.command == "contents":
        problems = check_contents(args.executable, args.data_folder)
    else:
        app = args.app[1:] if args.app[:1] == ["--"] else args.app
        if not app:
            parser.error("run needs a command after --")
        problems = run(app, args.gui)

    for problem in problems:
        print(f"::error::{problem}" if os.environ.get("GITHUB_ACTIONS") else problem, file=sys.stderr)
    if not problems:
        print("Smoke test passed.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
