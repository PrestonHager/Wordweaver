#!/usr/bin/env bash
# Put Sparkle.framework, which installs updates (src/updater_macos.py), in PyInstaller's dist/Wordweaver.app.
#
#   packaging/macos/add-sparkle.sh
#
# Run it from the repository root on macOS, after packaging/fetch_updater.py and PyInstaller.
# PyInstaller signed the app without a certificate ("ad hoc"), which adding a file breaks, so this signs it that way again.
# Apple silicon doesn't open an app without a signature, and Sparkle refuses an update that lost its one.
set -euo pipefail

test -d dist/Wordweaver.app || { echo "dist/Wordweaver.app is missing: run PyInstaller first." >&2; exit 1; }
test -d build/updater/Sparkle.framework || { echo "build/updater/Sparkle.framework is missing: run packaging/fetch_updater.py first." >&2; exit 1; }

rm -rf dist/Wordweaver.app/Contents/Frameworks/Sparkle.framework
# ditto keeps the framework's symlinks.
ditto build/updater/Sparkle.framework dist/Wordweaver.app/Contents/Frameworks/Sparkle.framework
"$(dirname "${BASH_SOURCE[0]}")/sign-app.sh" -
