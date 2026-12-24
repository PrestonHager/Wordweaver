#!/usr/bin/env bash
# Import the Developer ID Application certificate into a temporary keychain, for codesign on a CI runner.
#
#   MACOS_CERTIFICATE_P12=<base64 .p12> MACOS_CERTIFICATE_PASSWORD=<its password> packaging/macos/setup-keychain.sh
#
# The keychain is $RUNNER_TEMP/wordweaver-signing.keychain-db. The workflow deletes it when the job ends.
set -euo pipefail

: "${MACOS_CERTIFICATE_P12:?}" "${MACOS_CERTIFICATE_PASSWORD:?}" "${RUNNER_TEMP:?}"
KEYCHAIN="$RUNNER_TEMP/wordweaver-signing.keychain-db"
CERTIFICATE="$RUNNER_TEMP/wordweaver-certificate.p12"
KEYCHAIN_PASSWORD="$(openssl rand -base64 32)"

printf '%s' "$MACOS_CERTIFICATE_P12" | base64 --decode > "$CERTIFICATE"
security create-keychain -p "$KEYCHAIN_PASSWORD" "$KEYCHAIN"
security set-keychain-settings -lut 21600 "$KEYCHAIN"
security unlock-keychain -p "$KEYCHAIN_PASSWORD" "$KEYCHAIN"
security import "$CERTIFICATE" -k "$KEYCHAIN" -P "$MACOS_CERTIFICATE_PASSWORD" -T /usr/bin/codesign
rm -f "$CERTIFICATE"
# Let codesign use the key without asking.
security set-key-partition-list -S apple-tool:,apple:,codesign: -s -k "$KEYCHAIN_PASSWORD" "$KEYCHAIN" > /dev/null
# Put it first in the search list, keeping the keychains already there.
# shellcheck disable=SC2046  # The list is one keychain path per line, in quotes; xargs strips them.
security list-keychains -d user -s "$KEYCHAIN" $(security list-keychains -d user | xargs)
security find-identity -v -p codesigning "$KEYCHAIN"
