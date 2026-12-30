"""Local setup and preview. One random loopback port and capability per launch."""

import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import yaml
from dotenv import dotenv_values

from . import __version__
from . import desktop_audio as audio
from . import desktop_workflow as workflow
from .acquire import TidalerSettings
from .auth import SCOPES, TIDAL_WRITE_SCOPES, redirect_uri
from .cli import music_folders_confirmed
from .config import Config
from .errors import SyncError
from .storage import atomic_text

WEB = Path(__file__).with_name("web")
KEYS = ("SPOTIFY_CLIENT_ID", "TIDAL_CLIENT_ID", "TIDAL_CLIENT_SECRET")
FIELDS = {
    "library",
    "destinations",
    "music_dirs",
    "aiff_dir",
    "originals_dir",
    "rekordbox_xml",
    "output_format",
    "country_code",
    "download_limit",
    "playlists",
    "request_interval",
}
COMMANDS = {
    "spotify": ["auth", "spotify"],
    "tidal": ["auth", "tidal"],
    "mirrors": ["auth", "tidal", "--write"],
    "discover": ["playlists"],
    "index": ["music", "index"],
    "confirm": ["music", "index", "--confirm-folders"],
    "scan": ["local", "scan", "--desktop"],
    "match": ["local", "match", "--missing"],
    "sync": ["sync", "--mapped"],
    "tidalPreview": ["tidal-sync"],
    "tidalApply": ["tidal-sync", "--apply"],
    "xml": ["rekordbox", "export"],
    "report": ["music", "report"],
    "place": ["music", "apply", "--apply"],
}
PICKER = """on run
    tell current application to activate
    try
        return POSIX path of (choose folder with prompt "Choose a folder for DJ Library Sync")
    on error number -128
        return ""
    end try
end run"""
FROZEN = bool(getattr(sys, "frozen", False))


def pick_folder() -> str:
    result = subprocess.run(
        ["/usr/bin/osascript", "-e", PICKER], capture_output=True, text=True, timeout=300
    )
    if result.returncode:
        raise SyncError("Couldn’t open the folder chooser. Type the path instead.")
    return result.stdout.rstrip("\n").removesuffix("/") if result.stdout != "/\n" else "/"


def update_env(path: Path, values: dict[str, str]) -> None:
    """Only accept the three credentials. Never send stored values back to the page."""
    if not values:
        return
    if path.is_symlink():
        raise SyncError("The credentials file must be a regular file.")
    body = path.read_text() if path.exists() else ""
    for key, value in values.items():
        if (
            key not in KEYS
            or not isinstance(value, str)
            or not re.fullmatch(r"[A-Za-z0-9._~+/=-]{1,512}", value)
        ):
            raise SyncError("Check the credentials for spaces or extra characters.")
        pattern = rf"(?m)^[ \t]*(?:export[ \t]+)?{key}[ \t]*=.*$"
        body = re.sub(pattern, "", body).rstrip() + "\n" + key + "=" + value + "\n"
    atomic_text(path, body.lstrip("\n"), private_parent=False)


def check_paths(raw: dict[str, Any]) -> None:
    paths = ["originals_dir", "aiff_dir"]
    if raw["library"] == "rekordbox":
        paths.append("rekordbox_xml")
    for name in paths:
        val = raw[name]
        if not isinstance(val, str) or not val.strip() or not val.isprintable():
            raise SyncError("Give each storage location a valid path.")
        path = Path(val).expanduser()
        if not path.is_absolute():
            raise SyncError("Use Choose or enter a full path starting with / or ~/.")
        parent = path.parent if name == "rekordbox_xml" else path
        while not parent.exists():
            if parent.parent == Path("/Volumes"):
                raise SyncError(f"Connect the drive at {parent} first.")
            parent = parent.parent
        if not parent.is_dir() or not os.access(parent, os.W_OK):
            raise SyncError(f"Choose a writable folder instead of {parent}.")
        if name == "rekordbox_xml" and (path.is_symlink() or path.is_dir()):
            raise SyncError("Choose a regular .xml file for rekordbox.")
    if (
        Path(raw["originals_dir"]).expanduser().resolve()
        == Path(raw["aiff_dir"]).expanduser().resolve()
    ):
        raise SyncError("Use separate folders for originals and finished tracks.")
    for folder in raw["music_dirs"]:
        p = Path(folder).expanduser()
        if not p.is_absolute() or not p.is_dir() or not os.access(p, os.R_OK | os.X_OK):
            raise SyncError(f"Can’t read {folder}. Connect the drive or select another folder.")


class Setup:
    def __init__(self, root: Path):
        self.root = root
        self.path = root / "config.yaml"
        self.env = root / ".env"
        self.preview: bytes | None = None
        self.full: tuple[bytes, bool, dict[str, Any]] | None = None
        self.mirror: tuple[bytes, str] | None = None
        self.queue: dict[str, audio.Item] = {}
        self.audio_revision: bytes | None = None
        self.checked: dict[str, str] | None = None

    def raw(self) -> dict[str, Any]:
        if self.path.is_symlink() or self.env.is_symlink():
            raise SyncError("Settings and credentials must be regular files.")
        if not self.path.exists():
            return {}
        try:
            raw = yaml.safe_load(self.path.read_text())
        except yaml.YAMLError as exc:
            raise SyncError("Check config.yaml for invalid YAML.") from exc
        Config.parse(raw, self.path)
        return dict(raw)

    def state(self) -> dict[str, Any]:
        raw = self.raw()
        c = Config.parse(raw, self.path)
        credentials = dotenv_values(self.env, interpolate=False)
        existing = Path.home() / "Music/Music/Media.localized/Music"
        music = [str(p.absolute()) for p in c.music_dirs]
        if not self.path.exists() and existing.is_dir():
            music = [str(existing)]

        def cached(name: str) -> bool:
            path = c.data_dir / (name + "-tokens.json")
            if path.is_symlink() or not path.is_file():
                return False
            key = name.split("-")[0].upper() + "_CLIENT_ID"
            client_id = os.getenv(key, credentials.get(key))
            try:
                return bool(
                    client_id and json.loads(path.read_text()).get("client_id") == client_id
                )
            except (OSError, ValueError, AttributeError):
                return False

        def callback(service: str) -> str | None:
            try:
                return redirect_uri(service, credentials.get(service.upper() + "_REDIRECT_URI"))
            except SyncError:
                return None

        try:
            settings = TidalerSettings.load()
        except SyncError:
            settings = None
        originals = (
            c.originals_dir
            if "originals_dir" in raw or not settings
            else settings.download_base_path
        )
        return {
            "nativeWindow": FROZEN,
            "appVersion": __version__,
            "config": {
                "library": raw.get(
                    "library", "rekordbox" if c.output_format == "flac" else "music"
                ),
                "destinations": c.destinations
                if self.path.exists()
                else {"DJ": "DJ Sets"},
                "music_dirs": music,
                "aiff_dir": str(c.aiff_dir.absolute()),
                "originals_dir": str(originals.absolute()),
                "rekordbox_xml": str(c.rekordbox_xml.absolute()),
                "output_format": c.output_format,
                "download_limit": c.download_limit,
                "country_code": c.country_code,
                "playlists": c.playlists,
                "request_interval": c.request_interval,
            },
            "credentials": {key: bool(credentials.get(key) or os.getenv(key)) for key in KEYS},
            "callbacks": {service: callback(service) for service in ("spotify", "tidal")},
            "spotifyScopes": SCOPES["spotify"].split(),
            "tidalScopes": TIDAL_WRITE_SCOPES.split(),
            "tidalUser": c.tidal_auth == "user",
            "tidalUserScopes": SCOPES["tidal"].split(),
            "spotify": cached("spotify-user"),
            "tidal": cached("tidal-" + c.tidal_auth),
            "mirrors": cached("tidal-user_write"),
            "configPath": str(self.path),
            "confirmed": music_folders_confirmed(c.data_dir / "ledger.sqlite3", c.destinations),
            "ffmpeg": bool(audio.encoder(c)),
            "finishedAvailable": c.aiff_dir.is_dir(),
            "tidaler": workflow.executable(c) is not None,
            "tidalerSession": bool(settings and settings.token_state() == "present"),
            "tidalerReady": bool(
                settings
                and settings.lossless
                and "{track_id}" in settings.format_track
                and settings.download_base_path == originals
            ),
            "deletes": c.delete_originals,
            "foldersExist": c.aiff_dir.is_dir() and originals.is_dir(),
        }

    def save(self, payload: dict[str, Any]) -> dict[str, Any]:
        data = payload["config"]
        if set(data) != FIELDS:
            raise SyncError("Reload the setup page and try again.")
        raw = {**self.raw(), **data}
        c = Config.parse(raw, self.path)
        if c.library == "music" and c.output_format == "flac":
            raise SyncError("Choose AIFF, WAV or ALAC for Music.")
        check_paths(raw)
        raw["playlists"] = c.playlists
        body = yaml.safe_dump(raw, sort_keys=False, allow_unicode=True)
        values = payload.get("credentials", {})
        if values or not self.path.exists() or self.path.read_text() != body:
            self.preview = None
            self.checked = None
            self.queue.clear()
            self.full = None
            self.mirror = None
            update_env(self.env, values)
            atomic_text(self.path, body, private_parent=False)
        return self.state()

    def command(self, key: str) -> Any:
        args = COMMANDS[key]
        c = Config.parse(self.raw(), self.path)
        if key == "tidal" and c.tidal_auth == "user":
            args = [*args, "--user"]
        if key == "scan":
            args = [*args, *(v for path in audio.scan_roots(c) for v in ("--dir", str(path)))]
        if key == "tidalApply" and self.mirror:
            args = [*args, "--reviewed-plan", self.mirror[1]]
        return self.invoke(args, key)

    def invoke(self, args: list[str], key: str) -> Any:
        prefix = [sys.executable, "--cli"] if FROZEN else [sys.executable, "-m", "dj_sync.cli"]
        result = subprocess.run(
            [*prefix, *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=None if key == "run" else 3600,
        )
        if key == "run" and result.stdout and result.returncode in (0, 2):
            status = json.loads(result.stdout)
            if "stages" in status:
                if "tidaler login" in status["errors"].get("download", ""):
                    status["errors"]["download"] = (
                        "Tidaler needs a new sign-in. Open Audio files and select Check sign-in."
                    )
                return status
        if key in {"tidalPreview", "tidalApply"} and result.returncode == 2 and result.stdout:
            summary = json.loads(result.stdout)
            if "details" in summary:
                return summary
        if result.returncode:
            errors = [line for line in result.stderr.splitlines() if line.startswith("Error: ")]
            if errors and key not in {"spotify", "tidal", "mirrors"}:
                raise SyncError(errors[-1][7:500])
            if key == "sync" and result.stdout:
                failed = json.loads(result.stdout)["playlists"]
                names = ", ".join(k for k, v in failed.items() if v != "completed")
                raise SyncError(
                    "Couldn’t read every playlist. Check ownership and access for " + names
                )
            if key == "mirrors":
                raise SyncError(
                    "Check TIDAL user login and playlist permissions. Mirrors are optional."
                )
            if key in {"spotify", "tidal"}:
                raise SyncError(
                    "Connection failed. Check your app keys, callback address and consent."
                )
            raise SyncError("Couldn’t finish this step. Check your login and folder permissions.")
        if key in {"spotify", "tidal", "mirrors"}:
            return {"connected": True}
        return json.loads(result.stdout)

    def action(self, key: str, data: dict[str, Any]) -> Any:
        if key == "theme":
            if data["theme"] not in ("light", "dark"):
                raise SyncError("Choose light or dark mode.")
            atomic_text(self.root / ".dj-theme", data["theme"], private_parent=False)
            return {}
        if key == "state":
            return self.state()
        if key == "names":
            Config.parse({"destinations": data["destinations"]}, self.path)
            return True
        if key == "choose":
            return {"path": pick_folder()}
        if key == "save":
            return self.save(data)
        if not self.path.exists():
            raise SyncError("Save your settings first.")
        c = Config.parse(self.raw(), self.path)
        if key != "fullApply":
            self.full = None
        if key in {"tidalerLogin", "tidalerSettings"}:
            self.preview = self.mirror = None
            if key == "tidalerLogin":
                workflow.login(c)
            else:
                check_paths(self.raw())
                workflow.configure(c)
            return self.state()
        if key in {"fullPreview", "fullApply"}:
            self.preview = self.mirror = None
            check_paths(self.raw())
            revision = self.path.read_bytes()
            approved = None
            mirrors = data.get("mirrors", False)
            if type(mirrors) is not bool:
                raise SyncError("Choose whether to sync TIDAL playlists.")
            if key == "fullApply":
                pending, self.full = self.full, None
                if (
                    not pending
                    or pending[:2] != (revision, mirrors)
                    or data.get("confirmed") is not True
                ):
                    raise SyncError("Review the full sync again before starting.")
                approved = pending[2]
            if not c.playlists or not audio.scan_roots(c):
                raise SyncError("Select playlists and choose a music folder before syncing.")
            if mirrors and not self.state()["mirrors"]:
                raise SyncError("Authorize TIDAL playlists in Accounts.")
            if c.library == "music" and not music_folders_confirmed(
                c.data_dir / "ledger.sqlite3", c.destinations
            ):
                raise SyncError("Check and confirm the Music folders first.")
            workflow.configured(c)
            result = self.invoke(workflow.arguments(c, mirrors, approved), "run")
            if key == "fullPreview":
                if result["errors"]:
                    raise SyncError(
                        "Preview stopped. " + next(iter(result["errors"].values()))[:400]
                    )
                self.full = (revision, mirrors, result["reviewed"])
            return result
        if key in {"spotify", "tidal", "mirrors", "discover"}:
            self.mirror = None
            self.preview = None
            return self.command(key)
        if key == "tidalPreview":
            self.mirror = None
            self.preview = None
            if not c.playlists:
                raise SyncError("Select playlists to sync first.")
            if not self.state()["mirrors"]:
                raise SyncError("Authorize playlist access in Accounts first.")
            revision = self.path.read_bytes()
            self.command("sync")
            summary = self.command("tidalPreview")
            if (
                summary["would_add"]
                and not summary["not_planned"]
                and all(row["status"] in {"preview", "skipped"} for row in summary["details"])
            ):
                self.mirror = (revision, summary["plan_id"])
            summary["can_apply"] = self.mirror is not None
            return summary
        if key == "tidalApply":
            if not self.mirror or self.mirror[0] != self.path.read_bytes():
                raise SyncError("Preview the TIDAL changes again.")
            try:
                return self.command("tidalApply")
            finally:
                self.mirror = None
        if key in {"pickAudio", "pickAlbum", "findOriginals"}:
            check_paths(self.raw())
            self.queue.clear()
            sources = []
            folder = None
            if key == "pickAudio":
                sources = audio.choose_files()
                if not sources:
                    return {"items": []}
            elif key == "pickAlbum":
                selected = pick_folder()
                if not selected:
                    return {"items": []}
                folder = Path(selected)
            else:
                folder = c.originals_dir
            self.queue = {
                secrets.token_urlsafe(12): item for item in audio.prepare(c, sources, folder)
            }
            self.audio_revision = self.path.read_bytes()
            return {
                "items": [
                    {
                        "id": token,
                        "name": str(item.original.relative_to(c.originals_dir.resolve())),
                        "copy": item.transfer,
                        "size": item.size,
                        "exists": item.finished.exists(),
                    }
                    for token, item in self.queue.items()
                ]
            }
        if key == "audioFile":
            if (
                self.audio_revision != self.path.read_bytes()
                or data.get("id") not in self.queue
                or type(data.get("convert")) is not bool
            ):
                raise SyncError("Select your audio files again before starting a batch.")
            check_paths(self.raw())
            self.preview = None
            return audio.process(c, self.queue.pop(data["id"]), data["convert"])
        if key == "create":
            check_paths(self.raw())
            for directory in (c.aiff_dir, c.originals_dir):
                directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            return {"created": True}
        if key == "index" and c.library == "music":
            self.checked = self.command("index")["folders"]
            return self.checked
        if key == "confirm" and c.library == "music" and self.checked:
            if self.command("index")["folders"] != self.checked:
                self.checked = None
                raise SyncError("Folders changed. Check them again before confirming.")
            return self.command("confirm")
        if key == "preview":
            self.preview = None
            check_paths(self.raw())
            self.mirror = None
            if not c.playlists or not audio.scan_roots(c):
                raise SyncError("Choose at least one playlist and one existing music folder.")
            if c.library == "music" and not music_folders_confirmed(
                c.data_dir / "ledger.sqlite3", c.destinations
            ):
                raise SyncError("Confirm your Music folders before previewing.")
            revision = self.path.read_bytes()
            self.command("sync")
            scan = self.command("scan")
            match = self.command("match")
            plan = ""
            if c.library == "music":
                self.command("index")
                totals = self.command("report")["totals"]
                adds = totals.get("add_existing", 0)
                imports = totals.get("import_pending", 0) + totals.get("import_from_disk", 0)
                plan = f"Music will add {adds} existing entries and import up to {imports} files."
            self.preview = revision
            return {
                "plan": plan,
                "unmatched": match.get("unmatched", []),
                "files": scan["files_indexed"],
                "found": match["found"],
                "total": match["spotify_tracks"],
                "unreadable": scan["unreadable"],
            }
        if key == "finish" and self.preview == self.path.read_bytes():
            self.preview = None
            if c.library == "rekordbox":
                return self.command("xml")
            return self.command("place")
        raise SyncError("Check your folders and preview the saved settings first.")


class Server(ThreadingHTTPServer):
    def __init__(self, root: Path):
        self.secret = secrets.token_urlsafe(32)
        self.setup = Setup(root)
        self.busy = threading.Lock()
        self.active = time.monotonic()
        super().__init__(("127.0.0.1", 0), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.url = "http://" + self.host

    def service_actions(self) -> None:
        # In the Mac bundle the window owns the service lifetime.
        if FROZEN:
            return
        if not self.busy.locked() and time.monotonic() - self.active > 1800:
            self.active = time.monotonic()
            threading.Thread(target=self.shutdown, daemon=True).start()


class Handler(BaseHTTPRequestHandler):
    server: Server

    def log_message(self, format: str, *args: Any) -> None:
        pass

    def reply(self, status: int, body: bytes, mime: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; object-src 'none'; base-uri 'none'; "
            "frame-ancestors 'none'; form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/favicon.ico":
            self.reply(204, b"")
            return
        assets = {
            "/": "text/html",
            "/style.css": "text/css",
            "/app.js": "text/javascript",
            "/deck.svg": "image/svg+xml",
            "/waves.svg": "image/svg+xml",
        }
        if self.headers.get("Host") != self.server.host or self.path not in assets:
            self.reply(404, b"{}")
            return
        file = "index.html" if self.path == "/" else self.path[1:]
        body = (WEB / file).read_bytes()
        if file == "index.html":
            preference = self.server.setup.root / ".dj-theme"
            if (
                preference.is_file()
                and not preference.is_symlink()
                and preference.read_bytes() == b"light"
            ):
                body = body.replace(b'data-theme="dark"', b'data-theme="light"', 1)
        self.reply(200, body, assets[self.path])

    def do_POST(self) -> None:
        s = self.server
        if (
            self.headers.get("Host") != s.host
            or self.headers.get("Origin") != s.url
            or not secrets.compare_digest(
                self.headers.get("X-Setup", "").encode(), s.secret.encode()
            )
            or self.headers.get("Content-Type") != "application/json"
            or self.path != "/api"
        ):
            self.reply(403, b'{"error":"Reopen DJ Library Sync to start a new session."}')
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 512000:
                raise ValueError
            body = json.loads(self.rfile.read(size))
            if not s.busy.acquire(False):
                raise SyncError("A step is running. Wait for it to finish.")
            try:
                if body["action"] == "quit":
                    self.reply(200, b"{}")
                    self.wfile.flush()
                    s.shutdown()
                    return
                else:
                    result = s.setup.action(body["action"], body)
            finally:
                s.active = time.monotonic()
                s.busy.release()
            self.reply(200, json.dumps(result).encode())
        except SyncError as exc:
            self.reply(400, json.dumps({"error": str(exc)}).encode())
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
            RuntimeError,
            subprocess.SubprocessError,
        ):
            self.reply(
                400,
                b'{"error":"Check your settings, folder access and installed apps. Try again."}',
            )


def main() -> None:
    os.umask(0o077)
    if FROZEN:
        root = Path.home() / "Library/Application Support/DJ Library Sync"
        root.mkdir(parents=True, exist_ok=True)
        os.chdir(root)
        tools = Path(sys._MEIPASS) / "audio-tools"  # type: ignore[attr-defined]
        os.environ["PATH"] = f"{tools}:/opt/homebrew/bin:/usr/local/bin:" + os.environ.get(
            "PATH", ""
        )
    with Server(Path.cwd()) as server:
        if FROZEN:
            from .mac_window import run_window

            run_window(server, Path(sys._MEIPASS) / "DJWindow.dylib")  # type: ignore[attr-defined]
        else:
            webbrowser.open(server.url + "/#" + server.secret)
            server.serve_forever()


if __name__ == "__main__":
    main()
