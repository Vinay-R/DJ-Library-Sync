#!/bin/sh
# Publish one complete stable release. gh stages attachments before going live.
set -eu
cd "$(dirname "$0")/.."
notes=${1:?Pass the path to the Markdown release notes}
test -s "$notes"
. tools/sparkle.sh
out=dist/notarized
name=DJ-Library-Sync-arm64.zip
version=$(.venv/bin/python -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')
test "$(cat tools/sparkle-public-key.txt)" = "$("$sparkle/bin/generate_keys" --account "$sparkle_account" -p)"
signature=$(.venv/bin/python tools/check_update.py "$out")
"$sparkle/bin/sign_update" --account "$sparkle_account" --verify "$out/appcast.xml"
"$sparkle/bin/sign_update" --account "$sparkle_account" --verify "$out/$name" "$signature"
(cd "$out" && shasum -a 256 -c "$name.sha256")
gh release create "v$version" --repo Vinay-R/DJ-Library-Sync --target "$(git rev-parse HEAD)" \
    --title "DJ Library Sync v$version" --notes-file "$notes" --latest \
    "$out/$name" "$out/$name.sha256" "$out/appcast.xml"
