#!/usr/bin/env bash
# Put PyInstaller's dist/Wordweaver.app in a disk image, next to a link to /Applications to drag it onto.
#
#   packaging/macos/build-dmg.sh
#
# Run it from the repository root on macOS, after PyInstaller (and signing, if you sign).
# It writes dist/Wordweaver-<version>-macos.dmg on Apple Silicon, or dist/Wordweaver-<version>-macos-intel.dmg on an Intel Mac,
# since PyInstaller builds the app for the machine it runs on.
set -euo pipefail

VERSION="$(tr -d '\r\n' < VERSION)"
case "$(uname -m)" in
    arm64) SUFFIX="macos" ;;
    x86_64) SUFFIX="macos-intel" ;;
    *) echo "There's no disk image name for $(uname -m)." >&2; exit 1 ;;
esac
OUTPUT="dist/Wordweaver-${VERSION}-${SUFFIX}.dmg"
STAGING="build/dmg"

test -d dist/Wordweaver.app || { echo "dist/Wordweaver.app is missing: run PyInstaller first." >&2; exit 1; }

rm -rf "$STAGING" "$OUTPUT"
mkdir -p "$STAGING"
# ditto keeps the app's symlinks, extended attributes and code signature.
ditto dist/Wordweaver.app "$STAGING/Wordweaver.app"
ln -s /Applications "$STAGING/Applications"
hdiutil create -volname "Wordweaver ${VERSION}" -srcfolder "$STAGING" -fs HFS+ -format UDZO -ov "$OUTPUT"
ls -l "$OUTPUT"
