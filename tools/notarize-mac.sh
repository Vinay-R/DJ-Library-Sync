#!/bin/sh
# Submit the signed build or resume with the submission UUID as argument.
set -eu
cd "$(dirname "$0")/.."
: "${NOTARY_PROFILE:?Set NOTARY_PROFILE to a notarytool Keychain profile name}"
app="dist/signed/DJ Library Sync.app"
name="DJ-Library-Sync-$(uname -m).zip"
archive="dist/signed/$name"
mkdir -p build/notary dist/notarized
codesign --verify --strict --deep --verbose=1 "$app"
codesign --verify -R='anchor apple generic and certificate leaf[field.1.2.840.113635.100.6.1.13] exists' "$app"
id=${1:-}
if [ -z "$id" ]; then
    submission=$(mktemp build/notary/submit.XXXXXXXX)
    xcrun notarytool submit "$archive" --keychain-profile "$NOTARY_PROFILE" \
        --output-format plist > "$submission"
    id=$(plutil -extract id raw "$submission")
fi
printf 'Apple submission %s\n' "$id"
case "$id" in *[!0-9a-fA-F-]*|'') echo 'Expected a submission UUID.' >&2; exit 1 ;; esac
xcrun notarytool wait "$id" --keychain-profile "$NOTARY_PROFILE" --timeout 30m \
    --output-format plist > "build/notary/$id.plist"
status=$(plutil -extract status raw "build/notary/$id.plist")
printf 'Apple status %s\n' "$status"
xcrun notarytool log "$id" --keychain-profile "$NOTARY_PROFILE" > "build/notary/$id.json"
if [ "$status" != Accepted ]; then
    echo "Check build/notary/$id.json before resubmitting." >&2
    exit 1
fi
xcrun stapler staple "$app"
# Validate the actual ZIP after a fresh extraction, including the stapled ticket.
work=$(mktemp -d build/notary/check.XXXXXXXX)
ditto -c -k --keepParent "$app" "$work/$name"
ditto -x -k "$work/$name" "$work/unpacked"
copy="$work/unpacked/DJ Library Sync.app"
codesign --verify --strict --deep --verbose=1 "$copy"
xcrun stapler validate "$copy"
spctl --assess --type execute -vv "$copy"
if command -v syspolicy_check >/dev/null; then
    syspolicy_check distribution "$copy"
fi
mv "$work/$name" "dist/notarized/$name"
shasum -a 256 "dist/notarized/$name"
sh tools/update-feed.sh
