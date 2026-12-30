import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml
from dotenv import load_dotenv

from .errors import SyncError

DESTINATIONS = {"DJ": "Nu DJ Vibes", "Vibes": "Nu Vibes Vibes"}
# What downloads are converted to. Music.app cannot import FLAC; rekordbox and CDJs from the
# NXS2 generation on play all four.
OUTPUT_FORMATS = {"aiff": ".aiff", "wav": ".wav", "alac": ".m4a", "flac": ".flac"}
KEYS = {
    "data_dir",
    "country_code",
    "tidal_auth",
    "request_interval",
    "playlists",
    "music_dirs",
    "tidaler_bin",
    "aiff_dir",
    "download_limit",
    "ffmpeg_bin",
    "rekordbox_xml",
    "output_format",
    "delete_originals",
    "destinations",
    "library",
    "originals_dir",
}


@dataclass(frozen=True)
class Config:
    data_dir: Path
    country_code: str
    tidal_auth: str
    request_interval: float
    playlists: dict[str, str]
    music_dirs: tuple[Path, ...] = ()
    tidaler_bin: Path = Path(".venv-tidaler/bin/tidaler")
    aiff_dir: Path = Path("~/Music/Tidal-DL/AIFF").expanduser()
    download_limit: int = 50
    ffmpeg_bin: str = "ffmpeg"
    rekordbox_xml: Path = Path("data/rekordbox/rekordbox.xml")
    output_format: str = "aiff"
    delete_originals: bool = False
    destinations: dict[str, str] = field(default_factory=DESTINATIONS.copy)
    library: str = "music"
    originals_dir: Path = Path("~/Music/Tidal-DL/FLAC").expanduser()

    @classmethod
    def load(cls, path: Path) -> "Config":
        if not path.is_file():
            raise SyncError("Configuration missing. Copy config.example.yaml to config.yaml.")
        load_dotenv(path.parent / ".env", override=False)
        try:
            raw: Any = yaml.safe_load(path.read_text()) or {}
        except yaml.YAMLError as exc:
            raise SyncError(f"Invalid config: {path} is not valid YAML.") from exc
        return cls.parse(raw, path)

    @classmethod
    def parse(cls, raw: Any, path: Path) -> "Config":
        if not isinstance(raw, dict):
            raise SyncError(f"Invalid config: {path} must be a YAML mapping of key: value lines.")
        unknown = set(raw) - KEYS
        if unknown:
            raise SyncError(
                f"Invalid config: unknown key(s) {sorted(unknown)}. Allowed keys: {sorted(KEYS)}."
            )
        # Keep existing CLI defaults when an older config has no custom destinations.
        names = raw.get("destinations", DESTINATIONS)
        if not isinstance(names, dict) or not names:
            raise SyncError("Name at least one playlist folder.")
        seen = set()
        for group, name in names.items():
            if not isinstance(group, str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]*", group):
                raise SyncError("Invalid playlist folder identifier.")
            if (
                not isinstance(name, str)
                or not name
                or name.strip() != name
                or len(name) > 100
                or not name.isprintable()
                or "/" in name
            ):
                raise SyncError("Give each folder a name of 1–100 characters without slashes.")
            if name.casefold() in seen:
                raise SyncError("Give each playlist folder a different name.")
            seen.add(name.casefold())
        mappings_raw = raw.get("playlists")
        if mappings_raw is None:
            mappings_raw = {}
        if not isinstance(mappings_raw, dict):
            raise SyncError(
                "Invalid config: `playlists` must be a mapping of Spotify playlist ID (or "
                "open.spotify.com link) to a folder ID, e.g. `37i9dQZF1DXcBWIGoYBM5M: DJ`."
            )
        mappings: dict[str, str] = {}
        for key, value in mappings_raw.items():
            try:
                pid = playlist_id(str(key))
            except SyncError as exc:
                raise SyncError(
                    f"Invalid config: playlist key {str(key)!r} is not a Spotify playlist ID, "
                    "URI or open.spotify.com link."
                ) from exc
            if not isinstance(value, str) or value not in names:
                raise SyncError(
                    f"Invalid config: playlist {pid} is mapped to {value!r}; use one of "
                    f"{sorted(names)}."
                )
            if pid in mappings:
                raise SyncError(f"Invalid config: playlist {pid} is listed twice.")
            mappings[pid] = value
        try:
            library = raw.get("library", "music")
            if library not in ("music", "rekordbox"):
                raise ValueError("Choose Music or rekordbox")
            originals = raw.get("originals_dir", "~/Music/Tidal-DL/FLAC")
            if not isinstance(originals, str) or not originals.strip():
                raise ValueError("Choose a folder for the originals")
            country = raw.get("country_code", "US")
            if not isinstance(country, str) or not re.fullmatch(r"[A-Z]{2}", country):
                raise ValueError("country_code must be a two-letter code such as US or GB")
            mode = raw.get("tidal_auth", "client_credentials")
            if mode not in {"client_credentials", "user"}:
                raise ValueError("tidal_auth must be client_credentials or user")
            interval = float(raw.get("request_interval", 0.5))
            if not 0 <= interval <= 60:
                raise ValueError("request_interval must be between 0 and 60 seconds")
            directory = path.parent / raw.get("data_dir", "data")
            dirs = raw.get("music_dirs", [])
            if not isinstance(dirs, list) or not all(isinstance(d, str) and d for d in dirs):
                raise ValueError("music_dirs must be a list of folder paths")
            music = tuple(Path(d).expanduser() for d in dirs)
            limit = int(raw.get("download_limit", 50))
            if not 1 <= limit <= 500:
                raise ValueError("download_limit must be between 1 and 500")
            tidaler_bin = raw.get("tidaler_bin", ".venv-tidaler/bin/tidaler")
            aiff_dir = raw.get("aiff_dir", "~/Music/Tidal-DL/AIFF")
            ffmpeg = raw.get("ffmpeg_bin") or (
                "/opt/homebrew/bin/ffmpeg"
                if Path("/opt/homebrew/bin/ffmpeg").exists()
                else "ffmpeg"
            )
            if not all(isinstance(v, str) and v for v in (tidaler_bin, aiff_dir, ffmpeg)):
                raise ValueError("tidaler_bin, aiff_dir and ffmpeg_bin must be non-empty paths")
            rekordbox = raw.get("rekordbox_xml")
            if rekordbox is None:
                rekordbox_path = directory / "rekordbox" / "rekordbox.xml"
            elif isinstance(rekordbox, str) and rekordbox.endswith(".xml"):
                rekordbox_path = path.parent / Path(rekordbox).expanduser()
            else:
                raise ValueError("rekordbox_xml must be a path ending in .xml")
            output_format = str(raw.get("output_format", "aiff")).lower()
            if output_format not in OUTPUT_FORMATS:
                raise ValueError(
                    f"output_format must be one of {', '.join(OUTPUT_FORMATS)} "
                    f"(got {output_format!r})"
                )
            delete_originals = raw.get("delete_originals", False)
            if not isinstance(delete_originals, bool):
                raise ValueError("delete_originals must be true or false")
        except (ValueError, TypeError) as exc:
            raise SyncError(f"Invalid config: {exc}.") from exc
        return cls(
            directory,
            country,
            mode,
            interval,
            mappings,
            music,
            path.parent / Path(tidaler_bin).expanduser(),
            Path(aiff_dir).expanduser(),
            limit,
            ffmpeg,
            rekordbox_path,
            output_format,
            delete_originals,
            dict(names),
            library,
            Path(originals).expanduser(),
        )


def credential(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise SyncError(f"Missing {name}. Set it in the project .env file or environment.")
    return value


def playlist_id(value: str) -> str:
    if value.startswith("https://open.spotify.com/playlist/"):
        value = urlparse(value).path.split("/")[-1]
    elif value.startswith("spotify:playlist:"):
        value = value.split(":")[-1]
    if not re.fullmatch(r"[A-Za-z0-9]{22}", value):
        raise SyncError("Expected a Spotify playlist ID, URI, or open.spotify.com playlist link.")
    return value
