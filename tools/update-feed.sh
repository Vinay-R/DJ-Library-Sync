#!/bin/sh
# Re-run after notarization if the login keychain was locked.
set -eu
cd "$(dirname "$0")/.."
. tools/sparkle.sh
version=$(.venv/bin/python -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')
asset=DJ-Library-Sync-arm64.zip
out=dist/notarized
bin="$sparkle/bin"
test "$("$bin/generate_keys" --account "$sparkle_account" -p)" = "$(cat tools/sparkle-public-key.txt)" || {
    echo "The DJ Library Sync update key is missing or does not match the release key." >&2
    exit 1
}
# A one-item feed with an immutable, version-specific ZIP URL. Never sign an
# adjacent build, stale feed or release notes from another version by accident.
work=$(mktemp -d build/notary/feed.XXXXXXXX)
ln "$out/$asset" "$work/$asset"
"$bin/generate_appcast" --account "$sparkle_account" --maximum-deltas 0 \
    --download-url-prefix "$releases_url/download/v$version/" "$work"
"$bin/sign_update" --account "$sparkle_account" --verify "$work/appcast.xml"
signature=$(.venv/bin/python tools/check_update.py "$work")
"$bin/sign_update" --account "$sparkle_account" --verify "$work/$asset" "$signature"
(cd "$out" && shasum -a 256 "$asset" > "$asset.sha256")
mv "$work/appcast.xml" "$out/appcast.xml"
printf 'Signed update ready for v%s in %s\n' "$version" "$out"
