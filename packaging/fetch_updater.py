"""Download the library that installs updates on this OS into build/updater/, for Wordweaver.spec to bundle (#349, ADR 0014).

    uv run python packaging/fetch_updater.py

- Windows: build/updater/WinSparkle.dll
- macOS: build/updater/Sparkle.framework
- Linux: build/updater/appimageupdatetool/, unpacked from its AppImage

Each one is a pinned release from its own GitHub repository, checked against its SHA-256 before anything is unpacked.
To update one, pick a release and copy the file's sha256 from its "digest" in the GitHub API:

    gh api repos/<owner>/<repository>/releases/tags/<tag> --jq '.assets[] | .name + " " + .digest'
"""

import hashlib
import io
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path
from urllib.request import urlopen

OUTPUT = Path("build") / "updater"

DOWNLOADS = {
    "win32": ("https://github.com/vslavik/winsparkle/releases/download/v0.9.4/WinSparkle-0.9.4.zip",
              "6037df37fc263bd1650a1c4949681a9d40ffe991d01f35892a406cb5d103c976"),
    "darwin": ("https://github.com/sparkle-project/Sparkle/releases/download/2.11.1/Sparkle-2.11.1.tar.xz",
               "d1ab0b72bb04127d1bc3c530a65521a69399149c772d18937e4b5a18a73ade98"),
    "linux": ("https://github.com/AppImageCommunity/AppImageUpdate/releases/download/2.0.0-alpha-1-20251018/appimageupdatetool-x86_64.AppImage",
              "d976cdac667b03dee8cb23fb95ef74b042c406c5cbab3ff294d2b16efeaff84f"),
}

def download(url: str, sha256: str) -> bytes:
    with urlopen(url, timeout=60) as response:
        data = response.read()
    found = hashlib.sha256(data).hexdigest()
    if found != sha256:
        raise SystemExit(f"{url} doesn't match its pinned SHA-256: it's {found}.")
    return data

def unpack_winsparkle(data: bytes):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        # There's a 32-bit and an ARM one too.
        [name] = [name for name in archive.namelist() if name.endswith("/x64/Release/WinSparkle.dll")]
        (OUTPUT / "WinSparkle.dll").write_bytes(archive.read(name))

def unpack_sparkle(data: bytes):
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:xz") as archive:
        members = [member for member in archive.getmembers() if member.name.removeprefix("./").startswith("Sparkle.framework")]
        archive.extractall(OUTPUT, members, filter="data")
    # Only sandboxed apps need the XPC services, and Wordweaver isn't one. Without them there's less to sign.
    framework = OUTPUT / "Sparkle.framework"
    for services in [framework / "XPCServices", *framework.glob("Versions/*/XPCServices")]:
        if services.is_symlink():
            services.unlink()
        elif services.is_dir():
            shutil.rmtree(services)

def unpack_appimageupdatetool(data: bytes):
    appimage = (OUTPUT / "appimageupdatetool.AppImage").absolute()
    appimage.write_bytes(data)
    appimage.chmod(0o755)
    # An AppImage can unpack itself, which doesn't need FUSE.
    subprocess.run([str(appimage), "--appimage-extract"], cwd=OUTPUT, check=True, stdout=subprocess.DEVNULL)
    appimage.unlink()
    # Most of what's in it is never loaded, so only keep the tool, the libraries it links to, and the licenses.
    unpacked = OUTPUT / "squashfs-root"
    tool = Path("usr") / "bin" / "appimageupdatetool"
    linked = subprocess.run(["ldd", str((unpacked / tool).absolute())], check=True, capture_output=True, text=True).stdout
    if "not found" in linked:
        raise SystemExit(f"appimageupdatetool is missing a library:\n{linked}")
    bundled = (unpacked / "usr" / "lib").resolve()
    libraries = [Path(line.split(" => ")[1].rsplit(" (", 1)[0]) for line in linked.splitlines() if " => /" in line]
    kept = OUTPUT / "appimageupdatetool"
    for file in [tool, *(Path("usr") / "lib" / library.name for library in libraries if library.resolve().is_relative_to(bundled))]:
        (kept / file).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(unpacked / file, kept / file)
    if (unpacked / "usr" / "share" / "doc").is_dir():
        shutil.copytree(unpacked / "usr" / "share" / "doc", kept / "usr" / "share" / "doc")
    shutil.rmtree(unpacked)

UNPACK = {"win32": unpack_winsparkle, "darwin": unpack_sparkle, "linux": unpack_appimageupdatetool}

def main():
    if sys.platform not in DOWNLOADS:
        raise SystemExit(f"There's no updater for {sys.platform}.")
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir(parents=True)
    UNPACK[sys.platform](download(*DOWNLOADS[sys.platform]))
    print(f"Downloaded {', '.join(sorted(path.name for path in OUTPUT.iterdir()))} into {OUTPUT}")

if __name__ == "__main__":
    main()
