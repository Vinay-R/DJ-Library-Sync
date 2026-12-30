"""Offline release checks. Sparkle verifies the actual signatures during packaging."""

import plistlib
import runpy
from pathlib import Path
from zipfile import ZipFile

import pytest

check_update = runpy.run_path(str(Path(__file__).parents[1] / "tools/check_update.py"))[
    "check_update"
]


@pytest.fixture
def release(tmp_path):
    asset = tmp_path / "DJ-Library-Sync-arm64.zip"
    github = "https://github.com/Vinay-R/DJ-Library-Sync/releases"
    bundle = "com.vinayr.djlibrarysync"
    info = dict(
        CFBundleIdentifier=bundle,
        CFBundleVersion="1.2.3",
        CFBundleShortVersionString="1.2.3",
        SUFeedURL=f"{github}/latest/download/appcast.xml",
        SUPublicEDKey="sample",
        SUVerifyUpdateBeforeExtraction=True,
        SURequireSignedFeed=True,
        SURequireFeedBundleIdentifier=True,
        SUEnableAutomaticChecks=True,
        SUAutomaticallyUpdate=True,
    )
    with ZipFile(asset, "w") as z:
        z.writestr("DJ Library Sync.app/Contents/Info.plist", plistlib.dumps(info))
    (tmp_path / "appcast.xml").write_text(f"""
    <rss xmlns:sparkle="http://www.andymatuschak.org/xml-namespaces/sparkle">
      <channel><sparkle:bundleIdentifier>{bundle}</sparkle:bundleIdentifier>
        <item><sparkle:version>1.2.3</sparkle:version>
          <enclosure url="{github}/download/v1.2.3/{asset.name}"
                     length="{asset.stat().st_size}" sparkle:edSignature="signature"/>
        </item>
      </channel>
    </rss>""")
    return tmp_path


def test_feed_matches_packaged_app(release):
    assert check_update(release, "1.2.3", "sample") == "signature"
    with pytest.raises(ValueError, match="SUPublicEDKey"):
        check_update(release, "1.2.3", "another")
    with pytest.raises(ValueError, match="Version"):
        check_update(release, "1.2.4", "sample")


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("download/v1.2.3", "latest/download"),
        ("com.vinayr.djlibrarysync", "com.example.other"),
        (">1.2.3<", ">1.2.2<"),
        ('length="', 'length="9'),
        ("sparkle:edSignature", "other"),
    ],
)
def test_reject_mismatched_feed(release, old, new):
    feed = release / "appcast.xml"
    feed.write_text(feed.read_text().replace(old, new))
    with pytest.raises((KeyError, ValueError)):
        check_update(release, "1.2.3", "sample")
