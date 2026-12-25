"""Sign a release's builds and write what the in-app updaters read (#349, ADR 0014). The release workflow runs it.

    UPDATE_SIGNING_KEY=... uv run python packaging/make_appcast.py <folder with the builds> <version> <release notes as HTML>

It writes these into the same folder:
- appcast-windows.xml for WinSparkle, and appcast-macos.xml and appcast-macos-intel.xml for Sparkle
- Wordweaver-<version>-linux-x86_64.AppImage.sig for updater_linux.py: the version, the AppImage's SHA-256, and a signature of both

UPDATE_SIGNING_KEY is the Ed25519 private key as 32 bytes in base64, which packaging/setup-signing.sh updates makes. This stops if it
isn't the other half of packaging/update-public-key.txt, since then no copy of the app would accept the update.
"""

import base64
import hashlib
import os
import sys
import xml.etree.ElementTree as ElementTree
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from updater import DOWNLOAD_URL, appimage_name, sparkle_version

PUBLIC_KEY_FILE = ROOT / "packaging" / "update-public-key.txt"
SPARKLE = "http://www.andymatuschak.org/xml-namespaces/sparkle"

# Each feed, with the build it offers, the OS it's for, and the oldest version of it that runs the app.
FEEDS = [
    ("appcast-windows.xml", "Wordweaver-{}-windows-x86_64-setup.exe", "windows-x64", None),
    ("appcast-macos.xml", "Wordweaver-{}-macos.dmg", "macos", "14.0"),
    ("appcast-macos-intel.xml", "Wordweaver-{}-macos-intel.dmg", "macos", "14.0"),
]

def public_key(key: Ed25519PrivateKey) -> str:
    return base64.b64encode(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode()

def appcast(file: Path, version: str, notes: str, system: str, minimum: str | None, key: Ed25519PrivateKey) -> bytes:
    """A feed with the one version."""
    data = file.read_bytes()
    ElementTree.register_namespace("sparkle", SPARKLE)
    rss = ElementTree.Element("rss", version="2.0")
    channel = ElementTree.SubElement(rss, "channel")
    ElementTree.SubElement(channel, "title").text = "Wordweaver"
    item = ElementTree.SubElement(channel, "item")
    ElementTree.SubElement(item, "title").text = f"Wordweaver {version}"
    ElementTree.SubElement(item, "pubDate").text = format_datetime(datetime.now(timezone.utc))
    ElementTree.SubElement(item, f"{{{SPARKLE}}}version").text = sparkle_version(version)
    ElementTree.SubElement(item, f"{{{SPARKLE}}}shortVersionString").text = version
    if minimum is not None:
        ElementTree.SubElement(item, f"{{{SPARKLE}}}minimumSystemVersion").text = minimum
    ElementTree.SubElement(item, "description").text = notes
    ElementTree.SubElement(item, "enclosure", {
        "url": f"{DOWNLOAD_URL}/v{version}/{file.name}",
        "length": str(len(data)),
        "type": "application/octet-stream",
        f"{{{SPARKLE}}}os": system,
        f"{{{SPARKLE}}}edSignature": base64.b64encode(key.sign(data)).decode(),
    })
    return ElementTree.tostring(rss, encoding="utf-8", xml_declaration=True)

def appimage_signature(file: Path, version: str, key: Ed25519PrivateKey) -> str:
    payload = f"{version}\n{hashlib.sha256(file.read_bytes()).hexdigest()}\n"
    return payload + base64.b64encode(key.sign(payload.encode())).decode() + "\n"

def write_feeds(folder: Path, version: str, notes: str, key: Ed25519PrivateKey):
    for name, build, system, minimum in FEEDS:
        (folder / name).write_bytes(appcast(folder / build.format(version), version, notes, system, minimum, key))
    appimage = folder / appimage_name(version)
    (folder / f"{appimage.name}.sig").write_text(appimage_signature(appimage, version, key), encoding="ascii", newline="\n")

def main():
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(os.environ["UPDATE_SIGNING_KEY"].strip(), validate=True))
    if PUBLIC_KEY_FILE.read_text(encoding="ascii").strip() != public_key(key):
        raise SystemExit("UPDATE_SIGNING_KEY isn't the private key for packaging/update-public-key.txt.")
    write_feeds(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]).read_text(encoding="utf-8"), key)

if __name__ == "__main__":
    main()
