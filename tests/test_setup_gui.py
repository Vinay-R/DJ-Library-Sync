"""Offline desktop workflow. All paths and accounts are synthetic."""

import json
import stat

import pytest
import yaml

from dj_sync.config import Config
from dj_sync.errors import SyncError
from dj_sync.setup_gui import Setup


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    (tmp_path / "DJ collection").mkdir()
    return Setup(tmp_path)


def config(setup):
    return {
        **setup.state()["config"],
        "destinations": {"DJ": "Club & Café", "Vibes": "Warm up"},
        "music_dirs": [str(setup.root / "DJ collection")],
        "playlists": {"A" * 22: "DJ"},
    }


def test_save_and_reopen(setup):
    setup.path.write_text("tidaler_bin: my-tool\nffmpeg_bin: my-ffmpeg\n")
    setup.env.write_text("SPOTIFY_REDIRECT_URI=http://127.0.0.1:8765/callback\n")
    state = setup.action(
        "save", {"config": config(setup), "credentials": {"TIDAL_CLIENT_SECRET": "placeholder"}}
    )
    assert "placeholder" not in json.dumps(state)
    assert state["credentials"]["TIDAL_CLIENT_SECRET"]
    assert "SPOTIFY_REDIRECT_URI" in setup.env.read_text()
    assert stat.S_IMODE(setup.env.stat().st_mode) == 0o600
    fresh = Setup(setup.root)
    assert fresh.state()["config"] == state["config"]
    fresh.action("save", {"config": config(setup)})
    assert "placeholder" in setup.env.read_text()
    parsed = Config.parse(yaml.safe_load(setup.path.read_text()), setup.path)
    assert parsed.ffmpeg_bin == "my-ffmpeg"
    assert parsed.destinations["DJ"] == "Club & Café"
    assert parsed.tidaler_bin == setup.root / "my-tool"


@pytest.mark.parametrize(
    "changes",
    [
        {"destinations": {}},
        {"destinations": {"extra": "Sunsets"}},
        {"destinations": {"DJ": "Mix", "extra": "Night", "third": "mix"}},
        {"destinations": {"DJ": "Mix", "Vibes": "mix"}},
        {"destinations": {"DJ": "", "Vibes": "Music"}},
        {"destinations": {"DJ": "a/b", "Vibes": "Music"}},
        {"output_format": "flac", "library": "music"},
        {"music_dirs": ["nonexistent"]},
        {"music_dirs": ["/this-path-is-not-a-real-dj-library"]},
        {"playlists": {"bad": "DJ"}},
        {"aiff_dir": "~/Music/Tidal-DL/FLAC"},
        {"originals_dir": "relative/path"},
        {"rekordbox_xml": "/tmp/not-xml.txt"},
        {"download_limit": 501},
    ],
)
def test_invalid_settings_are_not_written(setup, changes):
    with pytest.raises(SyncError):
        setup.action("save", {"config": {**config(setup), **changes}})
    assert not setup.path.exists()


def test_reject_credential_injection(setup):
    with pytest.raises(SyncError):
        setup.action(
            "save",
            {"config": config(setup), "credentials": {"SPOTIFY_CLIENT_ID": "demo\nPATH=bad"}},
        )
    assert not setup.env.exists()
    assert not setup.path.exists()


def test_preview_required_and_invalidated_after_edit(setup, monkeypatch):
    c = {**config(setup), "library": "rekordbox", "output_format": "flac"}
    setup.action("save", {"config": c})
    calls = []

    def command(key):
        calls.append(key)
        return {"files_indexed": 10, "spotify_tracks": 8, "found": 6, "unreadable": 1}

    monkeypatch.setattr(setup, "command", command)
    with pytest.raises(SyncError):
        setup.action("finish", {})
    assert setup.action("preview", {})["found"] == 6
    assert calls == ["sync", "scan", "match"]
    setup.action("save", {"config": {**c, "country_code": "GB"}})
    with pytest.raises(SyncError):
        setup.action("finish", {})
    setup.action("preview", {})
    setup.action("finish", {})
    assert calls[-1] == "xml"
    with pytest.raises(SyncError):
        setup.action("finish", {})


def test_recheck_folder_identity(setup, monkeypatch):
    setup.action("save", {"config": config(setup)})
    ids = iter(["a", "b"])

    def command(key):
        assert key == "index"
        return {"folders": {"DJ": next(ids), "Vibes": "c"}}

    monkeypatch.setattr(setup, "command", command)
    setup.action("index", {})
    with pytest.raises(SyncError, match="Folders changed"):
        setup.action("confirm", {})


def test_storage_creation_is_explicit_and_preserves_existing_files(setup):
    c = config(setup)
    setup.action("save", {"config": c})
    assert not setup.state()["foldersExist"]
    setup.action("create", {})
    assert setup.state()["foldersExist"]
    original = setup.root / "Music/Tidal-DL/FLAC/example.flac"
    original.write_bytes(b"fixture")
    setup.action("create", {})
    assert original.read_bytes() == b"fixture"


@pytest.mark.parametrize(
    "fmt,extension", [("aiff", "aiff"), ("wav", "wav"), ("alac", "m4a"), ("flac", "flac")]
)
def test_connected_audio_to_dj_copy(setup, monkeypatch, fmt, extension):
    import shutil
    from pathlib import Path

    from mutagen.flac import FLAC

    from dj_sync.local_library import read_file

    cloud = setup.root / "Cloud"
    artist = cloud / "Artist & Guests"
    artist.mkdir(parents=True)
    src = artist / "My track.flac"
    shutil.copyfile(Path(__file__).parent / "fixtures/tone24_96k.flac", src)
    flac = FLAC(src)
    flac["TITLE"] = "My track"
    flac["ARTIST"] = "Music Friends"
    flac.save()
    old = src.read_bytes()
    c = {**config(setup), "library": "rekordbox", "output_format": fmt}
    setup.action("save", {"config": c})
    monkeypatch.setattr("dj_sync.setup_gui.pick_folder", lambda: str(cloud))
    preview = setup.action("pickAlbum", {})["items"]
    assert len(preview) == 1 and preview[0]["copy"]
    originals = Path(c["originals_dir"])
    assert not originals.exists()
    data = {"id": preview[0]["id"], "convert": True}
    result = setup.action("audioFile", data)
    assert result["converted"] and result["copied"], result
    assert src.read_bytes() == old == (originals / src.relative_to(cloud)).read_bytes()
    out = Path(c["aiff_dir"]) / artist.name / ("My track." + extension)
    tags = read_file(out, out.parent)
    assert tags.title == "My track" and tags.artists == ("Music Friends",)
    with pytest.raises(SyncError):
        setup.action("audioFile", data)
    before = out.stat().st_mtime_ns
    retry = setup.action("findOriginals", {})["items"][0]
    assert retry["exists"]
    assert setup.action("audioFile", {"id": retry["id"], "convert": True})["skipped"]
    assert out.stat().st_mtime_ns == before


def test_import_only_conflict_and_stale_selection(setup, monkeypatch):
    import shutil
    from pathlib import Path

    source = setup.root / "test.flac"
    shutil.copyfile(Path(__file__).parent / "fixtures/silence16.flac", source)
    monkeypatch.setattr("dj_sync.desktop_audio.choose_files", lambda: [source])
    c = config(setup)
    setup.action("save", {"config": c})

    def select():
        return {"id": setup.action("pickAudio", {})["items"][0]["id"], "convert": False}

    request = select()
    setup.action("save", {"config": {**c, "download_limit": 2}})
    with pytest.raises(SyncError):
        setup.action("audioFile", request)
    assert setup.action("audioFile", select())["copied"]
    assert not Path(c["aiff_dir"]).exists()
    request = select()
    source.write_bytes(b"changed")
    assert "changed" in setup.action("audioFile", request)["error"]
    assert "different original" in setup.action("audioFile", select())["error"]
    assert (Path(c["originals_dir"]) / "test.flac").read_bytes() != b"changed"


def test_mirror_requires_consent_and_preview(setup, monkeypatch):
    setup.action("save", {"config": config(setup)})
    calls = []

    def command(key):
        calls.append(key)
        return {
            "details": [{"status": "preview"}],
            "plan_id": "approved",
            "would_add": 5,
            "not_planned": [],
        }

    monkeypatch.setattr(setup, "command", command)
    with pytest.raises(SyncError, match="Authorize"):
        setup.action("tidalPreview", {})
    monkeypatch.setattr(setup, "state", lambda: {"mirrors": True})
    with pytest.raises(SyncError, match="Preview"):
        setup.action("tidalApply", {})
    assert setup.action("tidalPreview", {})["can_apply"]
    assert calls == ["sync", "tidalPreview"]
    setup.action("tidalApply", {})
    assert calls[-1] == "tidalApply"
    with pytest.raises(SyncError, match="Preview"):
        setup.action("tidalApply", {})
    setup.action("tidalPreview", {})
    setup.path.write_text(setup.path.read_text() + "\n")
    with pytest.raises(SyncError, match="Preview"):
        setup.action("tidalApply", {})


def test_converted_only_library_is_scanned_once(setup):
    from pathlib import Path

    from dj_sync.desktop_audio import scan_roots

    c = config(setup)
    target = Path(c["aiff_dir"])
    target.mkdir(parents=True)
    c["music_dirs"] = []
    assert scan_roots(Config.parse(c, setup.path)) == [target.resolve()]
    c["music_dirs"] = [str(target.parent), str(target)]
    assert scan_roots(Config.parse(c, setup.path)) == [target.parent.resolve()]


def test_music_scan_prefers_dj_copy_to_nested_flac(setup):
    import shutil
    from pathlib import Path

    from dj_sync.desktop_audio import usable_files
    from dj_sync.local_library import scan

    c = config(setup)
    src = Path(c["originals_dir"]) / "Clip.flac"
    src.parent.mkdir(parents=True)
    shutil.copyfile(Path(__file__).parent / "fixtures/silence16.flac", src)
    finished = Path(c["aiff_dir"]) / "Clip.aiff"
    finished.parent.mkdir(parents=True)
    finished.write_bytes(b"fixture")
    files, _ = scan([src.parent, finished.parent])
    for name in ("music", "rekordbox"):
        config_obj = Config.parse({**c, "library": name}, setup.path)
        assert [i.path for i in usable_files(config_obj, files)] == [str(finished)]


def test_appearance_is_separate_from_config(setup):
    setup.action("theme", {"theme": "light"})
    assert (setup.root / ".dj-theme").read_text() == "light"
    assert not setup.path.exists()
    with pytest.raises(SyncError):
        setup.action("theme", {"theme": "anything"})


def test_full_sync_requires_fresh_explicit_approval(setup, monkeypatch):
    from dj_sync import desktop_workflow as workflow

    options = {**config(setup), "library": "rekordbox"}
    setup.action("save", {"config": options})
    calls = []

    def invoke(args, key):
        assert key == "run"
        calls.append(args)
        return {"errors": {}, "reviewed": {"input_id": "a", "files_id": "b"}}

    monkeypatch.setattr(workflow, "configured", lambda c: c)
    monkeypatch.setattr(setup, "invoke", invoke)
    monkeypatch.setattr(setup, "state", lambda: {"mirrors": True})
    approve = {"confirmed": True, "mirrors": True}
    with pytest.raises(SyncError, match="Review"):
        setup.action("fullApply", approve)
    for bad in ({}, {"mirrors": True}, {"confirmed": True, "mirrors": False}):
        setup.action("fullPreview", {"mirrors": True})
        with pytest.raises(SyncError, match="Review"):
            setup.action("fullApply", bad)
    setup.action("fullPreview", {"mirrors": True})
    setup.path.write_text(setup.path.read_text() + "\n")
    with pytest.raises(SyncError, match="Review"):
        setup.action("fullApply", approve)
    setup.action("fullPreview", {"mirrors": True})
    assert all(args == ["run", "--desktop", "--no-music"] for args in calls)
    setup.action("fullApply", approve)
    assert {"--apply-tidal", "--apply-download", "--rekordbox-xml"} <= set(calls[-1])
    assert "--apply-music" not in calls[-1]
    with pytest.raises(SyncError, match="Review"):
        setup.action("fullApply", approve)
    music = Config.parse({**options, "library": "music"}, setup.path)
    args = workflow.arguments(music, False, {"input_id": "a", "files_id": "b"})
    assert {"--apply-music", "--archive-imported", "--no-tidal"} <= set(args)
    assert "--apply-tidal" not in args and "--rekordbox-xml" not in args


def test_tidaler_prompt_is_handled_without_terminal(setup, monkeypatch):
    from dj_sync import desktop_workflow as workflow

    c = Config.parse(config(setup), setup.path)
    launcher = setup.root / "fake-cli"
    launcher.write_text(
        "#!/bin/sh\n"
        'test "$1" = login || exit 1\n'
        "echo 'https://login.tidal.com/authorize?demo'\n"
        "read -r answer\n"
        'test "$answer" = "fake-response" || exit 2\n'
        "echo 'The login was successful.'\n"
    )
    launcher.chmod(0o700)
    monkeypatch.setattr(workflow, "require_cli", lambda c: launcher)
    monkeypatch.setattr(
        workflow.TidalerSettings,
        "load",
        lambda: workflow.TidalerSettings(setup.root, setup.root, workflow.TEMPLATE),
    )
    (setup.root / "token.json").touch()
    prompted = []

    def respond(url):
        prompted.append(url)
        return b"fake-response\n"

    monkeypatch.setattr(workflow, "_respond", respond)
    workflow.login(c)
    assert prompted == ["https://login.tidal.com/authorize?demo"]


def test_account_guide_uses_login_settings(setup, monkeypatch):
    from dj_sync.auth import SCOPES, TIDAL_WRITE_SCOPES

    for name in ("SPOTIFY_REDIRECT_URI", "TIDAL_REDIRECT_URI"):
        monkeypatch.delenv(name, raising=False)
    state = setup.state()
    assert state["callbacks"] == {
        "spotify": "http://127.0.0.1:8765/callback",
        "tidal": "http://127.0.0.1:8766/callback",
    }
    assert state["tidalScopes"] == TIDAL_WRITE_SCOPES.split()
    assert state["spotifyScopes"] == SCOPES["spotify"].split()
    assert not state["tidalUser"]
    setup.env.write_text("SPOTIFY_REDIRECT_URI=http://127.0.0.1:8801/callback\n")
    assert setup.state()["callbacks"]["spotify"] == "http://127.0.0.1:8801/callback"
    monkeypatch.setenv("TIDAL_REDIRECT_URI", "https://example.com/?code=sample-callback-secret")
    assert setup.state()["callbacks"]["tidal"] is None
    assert "sample-callback-secret" not in json.dumps(setup.state())


def test_guide_distinguishes_saved_keys_from_matching_login(setup, monkeypatch):
    monkeypatch.delenv("SPOTIFY_CLIENT_ID", raising=False)
    settings = config(setup)
    setup.save({"config": settings, "credentials": {"SPOTIFY_CLIENT_ID": "one"}})
    assert not setup.state()["spotify"]
    token = setup.root / "data/spotify-user-tokens.json"
    token.parent.mkdir(exist_ok=True)
    token.write_text(json.dumps({"client_id": "one", "access_token": "sample-only"}))
    assert setup.state()["spotify"]
    assert "sample-only" not in json.dumps(setup.state())
    setup.save({"config": settings, "credentials": {"SPOTIFY_CLIENT_ID": "two"}})
    assert not setup.state()["spotify"]
    token.write_text("broken")
    assert not setup.state()["spotify"]


def test_single_default_and_custom_folders_survive_reopening(setup):
    defaults = setup.state()["config"]["destinations"]
    assert defaults == {"DJ": "DJ Sets"}
    cfg = {**config(setup), "destinations": defaults}
    setup.action("save", {"config": cfg})
    assert Setup(setup.root).state()["config"]["destinations"] == defaults
    cfg["destinations"].update({"folder_b": "Morning", "folder_c": "Evening"})
    cfg["playlists"]["B" * 22] = "folder_c"
    setup.action("save", {"config": cfg})
    del cfg["destinations"]["folder_b"]
    cfg["destinations"]["folder_c"] = "Late sets"
    setup.action("save", {"config": cfg})
    saved = Setup(setup.root).state()["config"]
    assert saved["destinations"] == {"DJ": "DJ Sets", "folder_c": "Late sets"}
    assert saved["playlists"] == cfg["playlists"]
