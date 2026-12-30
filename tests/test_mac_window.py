"""Exercise the bundle's launch and shutdown paths without opening any windows."""

import tomllib
from pathlib import Path
from unittest.mock import Mock
from urllib.parse import urldefrag

import httpx
import pytest

from dj_sync import mac_window, setup_gui


@pytest.fixture
def native(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("PATH", "")
    monkeypatch.setattr(setup_gui, "FROZEN", True)
    monkeypatch.setattr(setup_gui.sys, "_MEIPASS", str(tmp_path), raising=False)
    monkeypatch.setattr(setup_gui.webbrowser, "open", lambda *_: pytest.fail("opened a tab"))
    library = Mock()

    def load(path):
        assert Path(path) == tmp_path / "DJWindow.dylib"
        return library

    monkeypatch.setattr(mac_window.ctypes, "CDLL", load)
    return library


def test_own_window_keeps_setup_alive_and_quits_from_help(native):
    def run(url, can_close):
        origin, secret = urldefrag(url.decode())
        assert origin.startswith("http://127.0.0.1:") and secret
        with httpx.Client(base_url=origin, trust_env=False) as client:
            assert client.post("/api", json={"action": "state"}).status_code == 403
            headers = {"Origin": origin.rstrip("/"), "X-Setup": secret}
            state = client.post("/api", headers=headers, json={"action": "state"}).json()
            assert state["nativeWindow"] is True
            metadata = Path(__file__).parents[1] / "pyproject.toml"
            assert state["appVersion"] == tomllib.loads(metadata.read_text())["project"]["version"]
            assert client.post("/api", headers=headers, json={"action": "quit"}).is_success

    native.DJRunWindow.side_effect = run
    setup_gui.main()
    native.DJStopWindow.assert_called_once_with()


def test_close_waits_for_current_action_and_stops_server(native, tmp_path):
    with setup_gui.Server(tmp_path) as server:

        def run(url, can_close):
            with server.busy:
                assert not can_close()
            assert can_close()

        native.DJRunWindow.side_effect = run
        mac_window.run_window(server, tmp_path / "DJWindow.dylib")
    native.DJStopWindow.assert_called_once_with()
