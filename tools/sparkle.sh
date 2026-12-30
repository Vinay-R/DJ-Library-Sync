# Sourced from the project root by the Mac release scripts.
sparkle_version=2.11.2
sparkle_sha=5bf1bedbee125ed4de7fa2499969976ba5bd8e2a5bd0c2e3a6ad8757178ac528
sparkle_account=com.vinayr.djlibrarysync
releases_url=https://github.com/Vinay-R/DJ-Library-Sync/releases
feed_url="$releases_url/latest/download/appcast.xml"
sparkle="$PWD/build/sparkle-$sparkle_version"
sparkle_archive="build/Sparkle-$sparkle_version.tar.xz"
mkdir -p build
if [ ! -f "$sparkle_archive" ]; then
    curl --proto '=https' --proto-redir '=https' -fLSs --retry 2 \
        "https://github.com/sparkle-project/Sparkle/releases/download/$sparkle_version/Sparkle-$sparkle_version.tar.xz" \
        -o "$sparkle_archive.download"
    mv "$sparkle_archive.download" "$sparkle_archive"
fi
echo "$sparkle_sha  $sparkle_archive" | shasum -a 256 -c - || exit 1
if [ ! -d "$sparkle" ]; then
    extracted=$(mktemp -d build/sparkle.XXXXXXXX)
    tar -xf "$sparkle_archive" -C "$extracted"
    mv "$extracted" "$sparkle"
fi
