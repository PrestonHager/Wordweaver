#!/usr/bin/env bash
# Wrap PyInstaller's Linux build (dist/Wordweaver/) in an AppImage, with its .zsync file for AppImage updates.
#
#   packaging/linux/build-appimage.sh
#
# Run it from the repository root after `uv run python -m PyInstaller --noconfirm Wordweaver.spec`.
# It writes dist/Wordweaver-<version>-linux-x86_64.AppImage and dist/Wordweaver-<version>-linux-x86_64.AppImage.zsync.
# It downloads a pinned appimagetool and AppImage runtime into build/appimage-tools/ and checks their SHA-256 sums.
set -euo pipefail

# To update these, pick a release and copy each file's sha256 from its "digest" in the GitHub API:
#   gh api repos/AppImage/appimagetool/releases/tags/<tag> --jq '.assets[] | .name + " " + .digest'
#   gh api repos/AppImage/type2-runtime/releases/tags/<tag> --jq '.assets[] | .name + " " + .digest'
APPIMAGETOOL_URL="https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage"
APPIMAGETOOL_SHA256="ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0"
RUNTIME_URL="https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64"
RUNTIME_SHA256="2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d"

# AppImage update tools, like Gear Lever, read this from the AppImage to find the newest release's .zsync file.
# The app itself (src/updater_linux.py) says which release's file it wants.
UPDATE_INFORMATION="gh-releases-zsync|PrestonHager|Wordweaver|latest|Wordweaver-*-linux-x86_64.AppImage.zsync"

ID="com.prestonhager.wordweaver"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VERSION="$(tr -d '\r\n' < VERSION)"
NAME="Wordweaver-${VERSION}-linux-x86_64.AppImage"
OUTPUT="dist/$NAME"
TOOLS="build/appimage-tools"
APPDIR="build/Wordweaver.AppDir"

test -x dist/Wordweaver/Wordweaver || { echo "dist/Wordweaver/Wordweaver is missing: run PyInstaller first." >&2; exit 1; }

download() {
    local url="$1" sha256="$2" file="$3"
    if ! { test -f "$file" && echo "$sha256  $file" | sha256sum --check --status; }; then
        curl --fail --location --silent --show-error --retry 3 --output "$file" "$url"
        echo "$sha256  $file" | sha256sum --check --quiet || { echo "$url doesn't match its pinned SHA-256." >&2; rm -f "$file"; exit 1; }
    fi
}
mkdir -p "$TOOLS"
download "$APPIMAGETOOL_URL" "$APPIMAGETOOL_SHA256" "$TOOLS/appimagetool"
download "$RUNTIME_URL" "$RUNTIME_SHA256" "$TOOLS/runtime-x86_64"
chmod +x "$TOOLS/appimagetool"

rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib" "$APPDIR/usr/share/applications" "$APPDIR/usr/share/metainfo" "$APPDIR/usr/share/mime/packages" \
    "$APPDIR/usr/share/icons/hicolor/256x256/apps" "$APPDIR/usr/share/icons/hicolor/256x256/mimetypes"
cp -a dist/Wordweaver "$APPDIR/usr/lib/wordweaver"
# What installs updates (src/updater_linux.py), from packaging/fetch_updater.py.
if test -d build/updater/appimageupdatetool; then
    cp -a build/updater/appimageupdatetool "$APPDIR/usr/lib/wordweaver/_internal/appimageupdatetool"
else
    echo "build/updater/appimageupdatetool is missing, so this AppImage can't update itself." >&2
fi
# The PyInstaller bootloader finds its files from /proc/self/exe, so AppRun can be a link to it.
ln -s usr/lib/wordweaver/Wordweaver "$APPDIR/AppRun"

cp "$HERE/$ID.desktop" "$APPDIR/$ID.desktop"
cp "$HERE/$ID.desktop" "$APPDIR/usr/share/applications/$ID.desktop"
cp "$HERE/$ID.png" "$APPDIR/$ID.png"
cp "$HERE/$ID.png" "$APPDIR/usr/share/icons/hicolor/256x256/apps/$ID.png"
cp "$HERE/$ID.png" "$APPDIR/usr/share/icons/hicolor/256x256/mimetypes/application-x-wordweaver-project.png"
ln -s "$ID.png" "$APPDIR/.DirIcon"
cp "$HERE/$ID.xml" "$APPDIR/usr/share/mime/packages/$ID.xml"
sed -e "s/@VERSION@/$VERSION/" -e "s/@DATE@/$(date -u +%Y-%m-%d)/" "$HERE/$ID.appdata.xml" > "$APPDIR/usr/share/metainfo/$ID.appdata.xml"

# appimagetool is an AppImage itself; extracting it instead of mounting it means the build machine doesn't need FUSE.
# It writes the .zsync file into the folder it runs in, so run it in dist/.
rm -f "$OUTPUT" "$OUTPUT.zsync"
(
    cd dist
    APPIMAGE_EXTRACT_AND_RUN=1 ARCH=x86_64 VERSION="$VERSION" "../$TOOLS/appimagetool" \
        --runtime-file "../$TOOLS/runtime-x86_64" \
        --updateinformation "$UPDATE_INFORMATION" \
        "../$APPDIR" "$NAME"
)
test -f "$OUTPUT.zsync" || { echo "appimagetool didn't write $OUTPUT.zsync." >&2; exit 1; }
ls -l "$OUTPUT" "$OUTPUT.zsync"
