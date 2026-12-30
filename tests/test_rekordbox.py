"""rekordbox XML export: file resolution order, tree shape, encoding, idempotence."""

import json
import time
from dataclasses import replace
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree as ET

import pytest

from dj_sync.cli import parser
from dj_sync.config import Config
from dj_sync.db import Ledger
from dj_sync.models import PlaylistItem, Snapshot
from dj_sync.pipeline import run_playlist
from dj_sync.rekordbox import build_export, location, write_rekordbox_xml


class Spotify:
    def __init__(self, items, playlist_id="playlist1", name="Floor Fillers"):
        self.snap = Snapshot(playlist_id, name, "v1", tuple(items), True)

    def full(self, playlist_id):
        return self.snap


class Catalog:
    def __init__(self, target):
        self.target = target

    def candidates(self, source):
        title, _, version = source.title.partition(" - ")
        return [replace(self.target, id="t-" + source.id, title=title, version=version)]


@pytest.fixture
def ledger(tmp_path):
    db = Ledger(tmp_path / "ledger.sqlite3")
    yield db
    db.close()


def track_id(ledger, spotify_id):
    return ledger.connection.execute(
        "SELECT track_id FROM service_tracks WHERE service='spotify' AND service_id=?",
        (spotify_id,),
    ).fetchone()[0]


@pytest.fixture
def seeded(ledger, source, target, tmp_path, make_aiff):
    """Three tracks: one converted AIFF, one found by the scan (odd path), one with no file."""
    second = replace(
        source, id="s2", title="Undertow", artists=("Nova Hale", "Someone"), isrc="GBAAA2600002"
    )
    third = replace(source, id="s3", title="Ghost", artists=("Nobody",), isrc=None)
    items = [PlaylistItem(0, source), PlaylistItem(1, second), PlaylistItem(2, third)]
    run_playlist(Spotify(items), Catalog(target), ledger, "playlist1", "US", "DJ")
    (tmp_path / "AIFF").mkdir()
    aiff = make_aiff(
        tmp_path / "AIFF" / "Artist - Night Drive [t-s1].aiff", audio=b"\x00\x01" * 44100
    )
    scanned = tmp_path / "Músic Library" / "Nova Hale & Someone" / "03 Undertow #1.aiff"
    scanned.parent.mkdir(parents=True)
    make_aiff(scanned)
    with ledger.connection:
        ledger.connection.execute(
            "INSERT INTO downloads(track_id,tidal_id,run_id,status,origin,attempts,flac_path,"
            "aiff_path,verified_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (track_id(ledger, "s1"), "t-s1", "r1", "converted", "tool", 1, None, str(aiff), 1.0),
        )
        ledger.connection.execute(
            "INSERT INTO local_assets(track_id,path,source,import_verified) VALUES(?,?,'scan',0)",
            (track_id(ledger, "s2"), str(scanned)),
        )
    return {"aiff": aiff, "scanned": scanned}


def test_export_lists_only_files_on_disk_in_spotify_order(ledger, seeded, tmp_path):
    out = tmp_path / "data" / "rekordbox" / "rekordbox.xml"
    summary = write_rekordbox_xml(ledger, {"playlist1": "DJ"}, out)
    assert summary["tracks"] == 2 and summary["entries"] == 2 and summary["missing"] == 1
    assert summary["by_source"] == {"music": 0, "converted": 1, "scan": 1}
    assert summary["missing_by_playlist"] == {"Floor Fillers": ["Nobody — Ghost"]}
    assert summary["writes_performed"] == 0
    root = ET.parse(out).getroot()
    assert root.get("Version") == "1.0.0"
    tracks = root.findall("./COLLECTION/TRACK")
    assert root.find("COLLECTION").get("Entries") == "2" and len(tracks) == 2
    by_name = {t.get("Name"): t for t in tracks}
    night = by_name["Night Drive - Extended Mix"]
    assert night.get("Kind") == "AIFF File"
    assert night.get("TotalTime") == "1" and night.get("SampleRate") == "44100"
    assert night.get("Comments") == "ISRC USAAA2600001"
    assert night.get("Location") == location(seeded["aiff"])
    under = by_name["Undertow"]
    assert under.get("Artist") == "Nova Hale, Someone"
    assert under.get("Location").startswith("file://localhost/")
    assert "#" not in under.get("Location") and " " not in under.get("Location")
    assert unquote(under.get("Location")[len("file://localhost") :]) == str(seeded["scanned"])
    playlist = root.find("./PLAYLISTS/NODE[@Name='ROOT']/NODE[@Name='Nu DJ Vibes']/NODE")
    assert playlist.get("Type") == "1" and playlist.get("Name") == "Floor Fillers"
    assert playlist.get("Entries") == "2"
    keys = [k.get("Key") for k in playlist.findall("TRACK")]
    ids = {t.get("Name"): t.get("TrackID") for t in tracks}
    assert keys == [ids["Night Drive - Extended Mix"], ids["Undertow"]]


def test_export_is_deterministic_and_touches_only_its_file(ledger, seeded, tmp_path):
    out = tmp_path / "x" / "rekordbox.xml"
    write_rekordbox_xml(ledger, {"playlist1": "DJ"}, out)
    first = out.read_bytes()
    time.sleep(0.01)
    write_rekordbox_xml(ledger, {"playlist1": "DJ"}, out)
    assert out.read_bytes() == first
    assert sorted(p.name for p in out.parent.iterdir()) == ["rekordbox.xml"]
    assert seeded["aiff"].is_file() and seeded["scanned"].is_file()


def test_file_that_vanished_is_reported_missing_not_listed(ledger, seeded, tmp_path):
    seeded["aiff"].unlink()
    export = build_export(ledger, {"playlist1": "DJ"})
    assert [t["Name"] for t in export["collection"]] == ["Undertow"]
    missing = export["playlists"][0]["missing"]
    assert [m["title"] for m in missing] == ["Night Drive - Extended Mix", "Ghost"]
    assert missing[0]["why"] == "not downloaded yet"


def test_music_app_copy_wins_over_staged_aiff_and_carries_energy_stars(
    ledger, seeded, tmp_path, make_aiff
):
    (tmp_path / "Music" / "Artist" / "A").mkdir(parents=True)
    owned = make_aiff(tmp_path / "Music" / "Artist" / "A" / "01 Night Drive.aiff")
    with ledger.connection:
        ledger.connection.execute(
            "INSERT INTO local_assets(track_id,path,source,music_persistent_id,import_verified) "
            "VALUES(?,?,'music','M1',1)",
            (track_id(ledger, "s1"), str(owned)),
        )
        ledger.connection.execute(
            "INSERT INTO energy_choices(music_id,stars,home_playlist,decided_at) "
            "VALUES('M1',4,NULL,1)"
        )
    export = build_export(ledger, {"playlist1": "DJ"})
    night = next(t for t in export["collection"] if t["Name"].startswith("Night"))
    assert night["source"] == "music" and night["Location"] == location(owned)
    assert night["Rating"] == 204


def test_never_synced_playlist_is_skipped_with_a_reason(ledger, seeded, tmp_path):
    summary = write_rekordbox_xml(
        ledger, {"playlist1": "DJ", "b" * 22: "Vibes"}, tmp_path / "r.xml"
    )
    assert summary["skipped_playlists"] == 1 and "sync --mapped" in summary["skipped"]["b" * 22]
    root = ET.parse(tmp_path / "r.xml").getroot()
    assert [n.get("Name") for n in root.findall("./PLAYLISTS/NODE/NODE")] == ["Nu DJ Vibes"]


def test_same_named_playlists_in_one_folder_stay_apart(ledger, source, target, tmp_path, make_aiff):
    for pid in ("playlist1", "playlist2"):
        run_playlist(
            Spotify([PlaylistItem(0, source)], pid, "Warm Up"),
            Catalog(target),
            ledger,
            pid,
            "US",
            "Vibes",
        )
    aiff = make_aiff(tmp_path / "a.aiff")
    with ledger.connection:
        ledger.connection.execute(
            "INSERT INTO local_assets(track_id,path,source,import_verified) VALUES(?,?,'scan',0)",
            (track_id(ledger, "s1"), str(aiff)),
        )
    write_rekordbox_xml(ledger, {"playlist1": "Vibes", "playlist2": "Vibes"}, tmp_path / "r.xml")
    root = ET.parse(tmp_path / "r.xml").getroot()
    names = [
        n.get("Name") for n in root.findall("./PLAYLISTS/NODE/NODE[@Name='Nu Vibes Vibes']/NODE")
    ]
    assert names == ["Warm Up", "Warm Up (playli)"]
    assert root.find("COLLECTION").get("Entries") == "1"


def test_config_rekordbox_xml_default_and_override(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("playlists: {}\n")
    assert Config.load(path).rekordbox_xml == tmp_path / "data" / "rekordbox" / "rekordbox.xml"
    path.write_text("playlists: {}\nrekordbox_xml: ~/Music/rekordbox/dj-sync.xml\n")
    assert Config.load(path).rekordbox_xml == Path("~/Music/rekordbox/dj-sync.xml").expanduser()
    path.write_text("playlists: {}\nrekordbox_xml: notes.txt\n")
    with pytest.raises(Exception, match="rekordbox_xml"):
        Config.load(path)


def test_cli_flags():
    args = parser().parse_args(["rekordbox", "export", "--out", "x.xml"])
    assert args.command == "rekordbox" and args.out == Path("x.xml")
    run = parser().parse_args(["run", "--no-music", "--rekordbox-xml", "--apply-download"])
    assert run.no_music and run.rekordbox_xml
    assert not parser().parse_args(["run"]).rekordbox_xml


def test_summary_is_json_serialisable(ledger, seeded, tmp_path):
    json.dumps(write_rekordbox_xml(ledger, {"playlist1": "DJ"}, tmp_path / "r.xml"))


def test_export_custom_names_preserves_folder_permissions(ledger, seeded, tmp_path):
    ledger.destinations = {"DJ": "Club & Café", "Vibes": "Road"}
    folder = tmp_path / "shared"
    folder.mkdir()
    folder.chmod(0o755)
    out = folder / "library.xml"
    write_rekordbox_xml(ledger, {"playlist1": "DJ"}, out)
    assert ET.parse(out).find("./PLAYLISTS/NODE/NODE").get("Name") == "Club & Café"
    assert folder.stat().st_mode & 0o777 == 0o755


def test_export_to_added_folder(ledger, seeded, tmp_path):
    ledger.destinations = {"DJ": "My sets", "folder_b": "Chill", "folder_c": "Road & Trip"}
    out = tmp_path / "sets.xml"
    write_rekordbox_xml(ledger, {"playlist1": "folder_c"}, out)
    folders = ET.parse(out).findall("./PLAYLISTS/NODE/NODE")
    assert [folder.get("Name") for folder in folders] == ["Road & Trip"]
