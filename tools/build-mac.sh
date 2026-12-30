#!/bin/sh
# Run from the public checkout with PyInstaller installed in .venv.
set -eu
cd "$(dirname "$0")/.."
mkdir -p build/icon.iconset build/audio-tools
set --
if [ -n "${SIGN_IDENTITY:-}" ]; then
    . tools/sparkle.sh
    test "$(uname -m)" = arm64 || { echo "Build releases on Apple silicon." >&2; exit 1; }
    test -s tools/sparkle-public-key.txt
    set -- -DDJ_SPARKLE -F"$sparkle" -framework Sparkle -Wl,-rpath,@loader_path
fi
# Copy the native window after PyInstaller so it doesn't flatten or rewrite Sparkle.
clang -mmacosx-version-min=12.0 -fobjc-arc -dynamiclib -framework Cocoa -framework WebKit "$@" \
    -install_name '@rpath/DJWindow.dylib' tools/MacWindow.m -o build/DJWindow.dylib
sh tools/build-tidaler.sh
.venv/bin/python - <<'PYTHON'
from pathlib import Path
import imageio_ffmpeg
import shutil
binary, = (Path(imageio_ffmpeg.__file__).parent / "binaries").glob("ffmpeg-*")
shutil.copy2(binary, "build/audio-tools/ffmpeg")
PYTHON
swift -module-cache-path "$PWD/build/swift-cache" tools/make-icon.swift build/icon.iconset
if [ ! -f build/DJ.icns ] || [ tools/make-icon.swift -nt build/DJ.icns ]; then iconutil -c icns build/icon.iconset -o build/DJ.icns; fi
export PYINSTALLER_CONFIG_DIR="$PWD/build/pyinstaller-cache"
set --
if [ -n "${SIGN_IDENTITY:-}" ]; then
    set -- --codesign-identity "$SIGN_IDENTITY" --distpath dist/signed --workpath build/signed
    export PYINSTALLER_STRICT_BUNDLE_CODESIGN_ERROR=1
    output=dist/signed
else
    output=dist
fi
.venv/bin/pyinstaller "$@" --noconfirm --windowed --onedir --name "DJ Library Sync" \
    --osx-bundle-identifier com.vinayr.djlibrarysync --icon build/DJ.icns \
    --add-binary "build/audio-tools/tidaler:audio-tools" --add-data "build/notices:notices" \
    --add-binary "build/audio-tools/ffmpeg:audio-tools" --add-data "tools/notices:notices" \
    --add-data "src/dj_sync/web:dj_sync/web" --paths src --specpath . tools/desktop.py
app="$output/DJ Library Sync.app"
frameworks="$app/Contents/Frameworks"
cp build/DJWindow.dylib "$frameworks/"
version=$(.venv/bin/python -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $version" "$app/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Add :CFBundleVersion string $version" "$app/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Add :NSAppleEventsUsageDescription string DJ Library Sync uses Music to check your folders and add the playlists you approve.' "$app/Contents/Info.plist"
if [ -n "${SIGN_IDENTITY:-}" ]; then
    ditto "$sparkle/Sparkle.framework" "$frameworks/Sparkle.framework"
    cp "$sparkle/LICENSE" "$app/Contents/Resources/notices/Sparkle-LICENSE.txt"
    framework="$frameworks/Sparkle.framework/Versions/B"
    sign_nested() {
        codesign --force --timestamp --options runtime --sign "$SIGN_IDENTITY" "$@"
    }
    # Preserve Sparkle's sandbox entitlements when re-signing its XPC services.
    for service in "$framework"/XPCServices/*.xpc; do
        sign_nested --preserve-metadata=entitlements "$service"
    done
    sign_nested "$framework/Autoupdate"
    sign_nested "$framework/Updater.app"
    sign_nested "$frameworks/Sparkle.framework"
    sign_nested "$frameworks/DJWindow.dylib"
    plist="$app/Contents/Info.plist"
    /usr/libexec/PlistBuddy -c 'Add :LSMinimumSystemVersion string 12.0' "$plist"
    /usr/libexec/PlistBuddy -c "Add :SUFeedURL string $feed_url" "$plist"
    /usr/libexec/PlistBuddy -c "Add :SUPublicEDKey string $(cat tools/sparkle-public-key.txt)" "$plist"
    for key in SUEnableAutomaticChecks SUAutomaticallyUpdate SUVerifyUpdateBeforeExtraction \
               SURequireSignedFeed SURequireFeedBundleIdentifier; do
        /usr/libexec/PlistBuddy -c "Add :$key bool true" "$plist"
    done
    # PyInstaller signed the Python runtime, including the one-file helper's runtime.
    # Grant only the outer executable permission to ask for Music automation.
    codesign --force --timestamp --options runtime --entitlements tools/mac-entitlements.plist \
        --sign "$SIGN_IDENTITY" "$app"
    codesign --verify --strict --deep --verbose=1 "$app"
    codesign --verify -R='anchor apple generic and certificate leaf[field.1.2.840.113635.100.6.1.13] exists' "$app"
else
    codesign --force --sign - "$frameworks/DJWindow.dylib"
    codesign --force --sign - "$app"
    codesign --verify --strict --deep "$app"
fi
ditto -c -k --keepParent "$app" "$output/DJ-Library-Sync-$(uname -m).zip"
