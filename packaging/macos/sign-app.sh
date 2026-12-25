#!/usr/bin/env bash
# Sign dist/Wordweaver.app and everything in it, and check the signature.
#
#   packaging/macos/sign-app.sh "Developer ID Application: ..."
#   packaging/macos/sign-app.sh -      # ad hoc, without a certificate
#
# Run it from the repository root on macOS, after packaging/macos/add-sparkle.sh.
set -euo pipefail

IDENTITY="$1"
APP="dist/Wordweaver.app"
SPARKLE="$APP/Contents/Frameworks/Sparkle.framework"
ENTITLEMENTS="$(dirname "${BASH_SOURCE[0]}")/entitlements.plist"

OPTIONS=(--force --sign "$IDENTITY")
# Notarization needs the hardened runtime and a timestamp. Without a certificate, the hardened runtime only stops libraries from loading.
if [ "$IDENTITY" != "-" ]; then
    OPTIONS+=(--options runtime --timestamp)
fi

codesign "${OPTIONS[@]}" --deep --entitlements "$ENTITLEMENTS" "$APP"
# --deep gives Sparkle's own programs the app's entitlements, and misses some, so sign them again from the inside out.
codesign "${OPTIONS[@]}" "$SPARKLE/Versions/B/Autoupdate"
codesign "${OPTIONS[@]}" "$SPARKLE/Versions/B/Updater.app"
codesign "${OPTIONS[@]}" "$SPARKLE"
codesign "${OPTIONS[@]}" --entitlements "$ENTITLEMENTS" "$APP"
codesign --verify --deep --strict --verbose=2 "$APP"
