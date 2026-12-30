"""Check the signed release metadata and return the enclosure signature for sign_update."""

import plistlib
import sys
import tomllib
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

RELEASES = "https://github.com/Vinay-R/DJ-Library-Sync/releases"
BUNDLE = "com.vinayr.djlibrarysync"
ASSET = "DJ-Library-Sync-arm64.zip"
NS = "{http://www.andymatuschak.org/xml-namespaces/sparkle}"


def check_update(directory: Path, version: str, key: str) -> str:
    archive = directory / ASSET
    with ZipFile(archive) as z:
        info = plistlib.loads(z.read("DJ Library Sync.app/Contents/Info.plist"))
    expected = {
        "CFBundleIdentifier": BUNDLE,
        "CFBundleShortVersionString": version,
        "CFBundleVersion": version,
        "SUFeedURL": f"{RELEASES}/latest/download/appcast.xml",
        "SUPublicEDKey": key,
        "SUVerifyUpdateBeforeExtraction": True,
        "SURequireSignedFeed": True,
        "SURequireFeedBundleIdentifier": True,
        "SUEnableAutomaticChecks": True,
        "SUAutomaticallyUpdate": True,
    }
    for field, value in expected.items():
        if info.get(field) != value:
            raise ValueError(f"Release app has unexpected {field}")
    (channel,) = ElementTree.parse(directory / "appcast.xml").findall("./channel")
    (item,) = channel.findall("item")
    (enclosure,) = item.findall("enclosure")
    if (
        channel.findtext(NS + "bundleIdentifier") != BUNDLE
        or item.findtext(NS + "version") != version
        or enclosure.get("url") != f"{RELEASES}/download/v{version}/{ASSET}"
        or enclosure.get("length") != str(archive.stat().st_size)
    ):
        raise ValueError("Appcast does not match the release app or versioned download")
    return enclosure.attrib[NS + "edSignature"]


if __name__ == "__main__":
    release = tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"]
    public_key = Path("tools/sparkle-public-key.txt").read_text().strip()
    print(check_update(Path(sys.argv[1]), release, public_key))
