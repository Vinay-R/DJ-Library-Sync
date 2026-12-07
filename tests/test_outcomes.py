"""Per-song outcomes: ready / in progress / can't download, each with a plain reason."""

from dataclasses import replace

import pytest

from dj_sync.cli import parser
from dj_sync.config import Config
from dj_sync.db import Ledger
from dj_sync.models import Match, PlaylistItem, Snapshot
from dj_sync.outcomes import build_outcomes, summary_lines, write_outcomes
from dj_sync.pipeline import run_playlist


class Spotify:
    def __init__(self, items):
        self.snap = Snapshot("playlist1", "Floor Fillers", "v1", tuple(items), True)

    def full(self, playlist_id):
        return self.snap


class Catalog:
    """Matches every title except those starting with 'Gone'."""

    def __init__(self, target):
        self.target = target

    def candidates(self, source):
        if source.title.startswith("Gone"):
            return []
        return [replace(self.target, id="t-" + source.id, title=source.title, version="")]


@pytest.fixture
def ledger(tmp_path):
    db = Ledger(tmp_path / "ledger.sqlite3")
    yield db
    db.close()


def tid(ledger, sid):
    return ledger.connection.execute(
        "SELECT track_id FROM service_tracks WHERE service='spotify' AND service_id=?", (sid,)
    ).fetchone()[0]


def test_each_song_gets_one_outcome_and_a_reason(ledger, source, target, tmp_path):
    songs = {
        "s1": "Converted Song",
        "s2": "Owned Song",
        "s3": "Gone From Tidal",
        "s4": "Withdrawn Song",
        "s5": "Queued Song",
        "s6": "Broken Convert",
    }
    items = [
        # Only s5 shares the catalog's ISRC, so only it matches cleanly with no file yet.
        PlaylistItem(
            i,
            replace(
                source,
                id=sid,
                title=title,
                isrc=target.isrc if sid == "s5" else None,
                duration_ms=target.duration_ms,
            ),
        )
        for i, (sid, title) in enumerate(songs.items())
    ]
    run_playlist(Spotify(items), Catalog(target), ledger, "playlist1", "US", "DJ")
    c = ledger.connection
    with c:
        for sid, status in (("s1", "converted"), ("s4", "unavailable"), ("s6", "downloaded")):
            c.execute(
                "INSERT INTO downloads(track_id,tidal_id,run_id,status,origin,attempts) "
                "VALUES(?,?,?,?,'tool',1)",
                (tid(ledger, sid), "t-" + sid, "r", status),
            )
        c.execute(
            "INSERT INTO local_assets(track_id,path,source,import_verified) VALUES(?,?,'scan',0)",
            (tid(ledger, "s2"), "/music/owned.aiff"),
        )
    result = build_outcomes(ledger, {"playlist1": "DJ"})
    by = {s["spotify_id"]: s for s in result["songs"]}
    assert result["total"] == 6
    assert result["counts"] == {"ready": 2, "waiting": 2, "not_available": 2}
    assert by["s1"]["reason"] == "Downloaded and converted"
    assert by["s2"]["reason"] == "Already in your library"
    assert by["s3"]["outcome"] == "not_available" and "Not on TIDAL" in by["s3"]["reason"]
    assert by["s4"]["outcome"] == "not_available" and "won't serve" in by["s4"]["reason"]
    assert by["s5"]["outcome"] == "waiting" and "not downloaded yet" in by["s5"]["reason"]
    assert by["s6"]["outcome"] == "waiting" and "conversion" in by["s6"]["reason"]
    assert by["s3"]["song"] == "Artist — Gone From Tidal"
    assert by["s3"]["playlists"] == ["Floor Fillers"]

    lines = summary_lines(result)
    assert lines[0] == "2 of 6 songs are ready to play."
    assert lines[1] == "2 still in progress, 2 can't be downloaded."
    assert any(x.startswith("- Artist — Gone From Tidal: Not on TIDAL") for x in lines)
    assert not any("Converted Song" in x for x in lines)

    md = write_outcomes(tmp_path / "reports", result).read_text()
    assert "## Can't download (2)" in md and "## In progress (2)" in md
    assert "Gone From Tidal" in md and "(Floor Fillers)" in md


def test_summary_caps_the_list_and_counts_the_rest():
    songs = [
        {"song": f"A — {i}", "outcome": "not_available", "reason": "Not on TIDAL", "playlists": []}
        for i in range(30)
    ]
    result = {
        "total": 30,
        "counts": {"ready": 0, "waiting": 0, "not_available": 30},
        "songs": songs,
        "never_synced": [],
    }
    lines = summary_lines(result, limit=25)
    assert len([x for x in lines if x.startswith("- A")]) == 25
    assert lines[-1] == "- … and 5 more in the full report."


def test_manual_review_statuses_read_as_plain_reasons():
    from dj_sync.outcomes import MATCH_REASONS

    assert set(MATCH_REASONS) >= {"unmatched", "ambiguous", "unavailable", "error", "skipped"}
    assert Match("unmatched").status in MATCH_REASONS


def test_config_output_format_and_delete_originals(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("playlists: {}\n")
    config = Config.load(path)
    assert config.output_format == "aiff" and config.delete_originals is False
    path.write_text("playlists: {}\noutput_format: ALAC\ndelete_originals: true\n")
    config = Config.load(path)
    assert config.output_format == "alac" and config.delete_originals is True
    for bad in ("output_format: mp3", "delete_originals: yes please"):
        path.write_text(f"playlists: {{}}\n{bad}\n")
        with pytest.raises(Exception, match=bad.split(":")[0]):
            Config.load(path)


def test_songs_command_parses():
    assert parser().parse_args(["songs"]).command == "songs"


def test_music_apply_refuses_flac(tmp_path, capsys):
    from dj_sync.cli import main

    path = tmp_path / "config.yaml"
    path.write_text("playlists: {}\noutput_format: flac\n")
    assert main(["--config", str(path), "music", "apply"]) == 2
    assert "can't import FLAC" in capsys.readouterr().err


def test_review_exhausted_and_possibly_owned_have_honest_reasons(ledger, source, target):
    from dj_sync.acquire import MAX_ATTEMPTS

    items = [
        PlaylistItem(i, replace(source, id=sid, title=sid.upper()))
        for i, sid in enumerate(["r1", "f1", "f2", "p1"])
    ]
    run_playlist(Spotify(items), Catalog(target), ledger, "playlist1", "US", "DJ")
    c = ledger.connection
    with c:
        for sid, status, attempts in (
            ("r1", "review", 1),
            ("f1", "failed", 1),
            ("f2", "failed", MAX_ATTEMPTS),
        ):
            c.execute(
                "INSERT INTO downloads(track_id,tidal_id,run_id,status,origin,attempts) "
                "VALUES(?,?,?,?,'tool',?)",
                (tid(ledger, sid), "t-" + sid, "r", status, attempts),
            )
        c.execute(
            "INSERT INTO sync_status VALUES(?,'local_file_detected','possibly_found',1,1)",
            (tid(ledger, "p1"),),
        )
    by = {s["spotify_id"]: s for s in build_outcomes(ledger, {"playlist1": "DJ"})["songs"]}
    assert by["r1"]["outcome"] == "waiting" and "review page" in by["r1"]["reason"]
    assert by["f1"]["outcome"] == "waiting" and "retried next run" in by["f1"]["reason"]
    assert by["f2"]["outcome"] == "not_available" and "not retried" in by["f2"]["reason"]
    assert by["p1"]["outcome"] == "not_available" and "uncertain" in by["p1"]["reason"]
