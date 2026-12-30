import json

import pytest

from dj_sync.cli import main, parser
from dj_sync.config import Config, playlist_id
from dj_sync.errors import SyncError
from dj_sync.storage import process_lock


def test_environment_overrides_env_file(tmp_path, monkeypatch):
    monkeypatch.setenv("SPOTIFY_CLIENT_ID", "environment")
    (tmp_path / ".env").write_text("SPOTIFY_CLIENT_ID=file\n")
    path = tmp_path / "config.yaml"
    path.write_text("playlists:\n  aaaaaaaaaaaaaaaaaaaaaa: DJ\n")
    config = Config.load(path)
    assert config.playlists == {"a" * 22: "DJ"}
    import os

    assert os.environ["SPOTIFY_CLIENT_ID"] == "environment"


@pytest.mark.parametrize(
    "content",
    [
        "dry_run: false",
        "playlists: []",
        "country_code: usa",
        "playlists:\n  aaaaaaaaaaaaaaaaaaaaaa: Sets",
        "request_interval: -1",
        "tidal_auth: cookies",
    ],
)
def test_unsafe_or_invalid_configuration_rejected(tmp_path, content):
    path = tmp_path / "config.yaml"
    path.write_text(content)
    with pytest.raises(SyncError):
        Config.load(path)


def test_playlist_keys_accept_links_and_uris(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text(
        "playlists:\n"
        f"  https://open.spotify.com/playlist/{'a' * 22}?si=xyz: DJ\n"
        f"  spotify:playlist:{'b' * 22}: Vibes\n"
    )
    assert Config.load(path).playlists == {"a" * 22: "DJ", "b" * 22: "Vibes"}


@pytest.mark.parametrize(
    ("content", "hint"),
    [
        ("dry_run: false", "unknown key"),
        ("playlists:\n  not-an-id: DJ", "not a Spotify playlist ID"),
        ("playlists:\n  aaaaaaaaaaaaaaaaaaaaaa: Sets", "use one of"),
        (f"playlists:\n  {'a' * 22}: DJ\n  spotify:playlist:{'a' * 22}: Vibes", "twice"),
        ("country_code: usa", "country_code"),
        ("download_limit: 0", "download_limit"),
    ],
)
def test_config_errors_name_the_offending_setting(tmp_path, content, hint):
    path = tmp_path / "config.yaml"
    path.write_text(content)
    with pytest.raises(SyncError, match=hint):
        Config.load(path)


def test_run_accepts_no_music_flag():
    args = parser().parse_args(["run", "--no-music", "--apply-download"])
    assert args.no_music and args.apply_download and not args.apply_music
    assert not parser().parse_args(["run"]).no_music


def test_doctor_finds_existing_tidaler_without_our_venv(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    (tmp_path / "xdg" / "tidaler").mkdir(parents=True)
    (tmp_path / "xdg" / "tidaler" / "settings.json").write_text(
        json.dumps(
            {
                "download_base_path": "~/download",
                "format_track": "Tracks/{track_title}",
                "quality_audio": "HI_RES_LOSSLESS",
            }
        )
    )
    (tmp_path / "xdg" / "tidaler" / "token.json").write_text("{}")
    path = tmp_path / "config.yaml"
    path.write_text("playlists: {}\n")
    main(["--config", str(path), "doctor"])
    result = json.loads(capsys.readouterr().out)
    tidaler = result["tidaler"]
    assert tidaler["installed"] is False
    assert any("setup-tidaler.sh" in f for f in tidaler["fixes"])
    assert any("format_track" in f for f in tidaler["fixes"])
    assert tidaler["found"]["settings_present"] is True
    assert tidaler["found"]["session_present"] is True
    assert tidaler["found"]["config_dir"] == str(tmp_path / "xdg" / "tidaler")
    assert tidaler["lossless"] is True
    assert tidaler["session"] == "present"
    assert result["music_app"]["folders_confirmed"] is False
    assert result["paths"]["music_dirs"] == []
    assert result["paths"]["aiff_dir"]["exists"] is False
    assert not (tmp_path / "data").exists()


def test_doctor_reports_whether_music_dirs_exist(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "nowhere"))
    (tmp_path / "Rekordbox Music").mkdir()
    path = tmp_path / "config.yaml"
    path.write_text(
        "playlists: {}\n"
        f"music_dirs:\n  - {tmp_path / 'Rekordbox Music'}\n  - {tmp_path / 'gone'}\n"
        f"aiff_dir: {tmp_path / 'Rekordbox Music'}\n"
    )
    main(["--config", str(path), "doctor"])
    result = json.loads(capsys.readouterr().out)
    assert [d["exists"] for d in result["paths"]["music_dirs"]] == [True, False]
    assert result["paths"]["aiff_dir"]["exists"] is True


def test_doctor_reports_tidaler_quality(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    (tmp_path / "xdg" / "tidaler").mkdir(parents=True)
    (tmp_path / "xdg" / "tidaler" / "settings.json").write_text(
        json.dumps({"download_base_path": "~/download", "format_track": "Tracks/{track_title}"})
    )
    binary = tmp_path / "tidaler"
    binary.write_text("#!/bin/sh\necho 0.1.8\n")
    binary.chmod(0o755)
    path = tmp_path / "config.yaml"
    path.write_text(f"playlists: {{}}\ntidaler_bin: {binary}\n")
    main(["--config", str(path), "doctor"])
    result = json.loads(capsys.readouterr().out)
    assert result["tidaler"]["quality_audio"] == "HIGH"
    assert result["tidaler"]["lossless"] is False
    assert result["tidaler"]["track_id_in_filenames"] is False
    assert any("quality_audio HI_RES_LOSSLESS" in f for f in result["tidaler"]["fixes"])


def test_no_apply_command():
    with pytest.raises(SystemExit):
        parser().parse_args(["sync", "--playlist", "a" * 22, "--apply"])


def test_limit_cannot_exceed_ten():
    with pytest.raises(SystemExit):
        parser().parse_args(["sync", "--playlist", "a" * 22, "--limit", "11"])


def test_doctor_no_secrets_or_network(tmp_path, monkeypatch, capsys):
    for name in ["SPOTIFY_CLIENT_ID", "TIDAL_CLIENT_ID", "TIDAL_CLIENT_SECRET"]:
        monkeypatch.delenv(name, raising=False)
    path = tmp_path / "config.yaml"
    path.write_text("playlists: {}\n")
    assert main(["--config", str(path), "doctor"]) == 2
    result = json.loads(capsys.readouterr().out)
    assert result["live_api_access"] == "not_checked"
    assert result["missing_credentials"] == [
        "SPOTIFY_CLIENT_ID",
        "TIDAL_CLIENT_ID",
        "TIDAL_CLIENT_SECRET",
    ]


def test_playlist_url_parsing():
    assert playlist_id("https://open.spotify.com/playlist/" + "a" * 22 + "?si=x") == "a" * 22
    assert playlist_id("spotify:playlist:" + "a" * 22) == "a" * 22
    with pytest.raises(SyncError):
        playlist_id("../../x")


def test_process_lock_prevents_concurrent_token_rotation(tmp_path):
    with process_lock(tmp_path):
        with pytest.raises(SyncError):
            with process_lock(tmp_path):
                pytest.fail("Lock must not be acquired twice")


def test_unhashable_playlist_value_names_the_playlist(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text(f"playlists:\n  {'a' * 22}: [DJ]\n")
    with pytest.raises(SyncError, match="mapped to"):
        Config.load(path)
