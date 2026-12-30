"""Desktop adapter for the project's installed command-line tools."""

import os
import re
import selectors
import shutil
import subprocess
import sys
import time
import webbrowser
from dataclasses import replace
from pathlib import Path
from typing import Any

from .acquire import TidalerSettings, _ps_output, gui_running
from .config import Config
from .desktop_audio import encoder, scan_roots
from .errors import SyncError

TEMPLATE = "Tracks/{artist_name} - {track_title}{track_explicit} [{track_id}]"
CALLBACK_DIALOG = (
    """
tell current application to activate
set response to display dialog "Finish signing in to Tidaler in your browser. """
    """Copy the full address of the final TIDAL page (it may say ‘Oops’) and paste it here." """
    """default answer "" with hidden answer with title "DJ Library Sync • Tidaler" """
    """buttons {"Cancel", "Finish sign-in"} default button 2 cancel button 1
return text returned of response
"""
)


def executable(c: Config) -> Path | None:
    if getattr(sys, "frozen", False):
        path = Path(sys._MEIPASS) / "audio-tools" / "tidaler"  # type: ignore[attr-defined]
        if path.is_file():
            return path
    candidate = c.tidaler_bin if c.tidaler_bin.is_file() else Path(shutil.which("tidaler") or "")
    return candidate if candidate.is_file() and os.access(candidate, os.X_OK) else None


def require_cli(c: Config) -> Path:
    binary = executable(c)
    if not binary:
        raise SyncError("Tidaler is missing. Open the bundled Mac app.")
    if gui_running(_ps_output()):
        raise SyncError("Quit the separate Tidaler app before continuing.")
    return binary


def configured(c: Config) -> Config:
    """Resolve the packaged tools at launch, including after a move in Finder."""
    binary = require_cli(c)
    ffmpeg = encoder(c)
    if not ffmpeg:
        raise SyncError("FFmpeg is missing. Open the bundled Mac app.")
    settings = TidalerSettings.load()
    if settings.download_base_path.resolve() != c.originals_dir.resolve() or not (
        settings.lossless and "{track_id}" in settings.format_track
    ):
        raise SyncError("Check Tidaler settings in Audio files before running the full sync.")
    if settings.token_state() != "present":
        raise SyncError("Sign in to Tidaler in Audio files.")
    if c.output_format == "flac" and c.library == "music":
        raise SyncError("Choose AIFF, WAV or ALAC for Music.")
    return replace(
        c,
        tidaler_bin=binary,
        ffmpeg_bin=ffmpeg,
        music_dirs=tuple(scan_roots(c)),
        delete_originals=False,
    )


def configure(c: Config) -> None:
    binary = require_cli(c)
    options = {
        "download_base_path": str(c.originals_dir),
        "quality_audio": "HI_RES_LOSSLESS",
        "format_track": TEMPLATE,
    }
    for key, value in options.items():
        proc = subprocess.run([str(binary), "cfg", key, value], capture_output=True, timeout=90)
        if proc.returncode:
            raise SyncError("Tidaler could not update its preferences. Check Audio files again.")
    s = TidalerSettings.load()
    if s.download_base_path != c.originals_dir or s.format_track != TEMPLATE or not s.lossless:
        raise SyncError("Tidaler did not save all three preferences. Check Audio files again.")


def _respond(url: str) -> bytes:
    # The CLI prompts on stdin. Keep the single-use response out of browser state,
    # command arguments, logs, reports and the local HTTP interface.
    if not webbrowser.open(url):
        raise SyncError("Couldn’t open your browser for Tidaler.")
    dialog = subprocess.run(
        ["/usr/bin/osascript", "-e", CALLBACK_DIALOG], capture_output=True, timeout=360
    )
    response = dialog.stdout.strip()
    if dialog.returncode:
        raise SyncError("Tidaler sign-in cancelled.")
    if not re.fullmatch(rb"https://tidal\.com/android/login/auth\?[^\s]+", response):
        raise SyncError("Enter the full address from the final TIDAL page.")
    return response + b"\n"


def login(c: Config) -> None:
    binary = require_cli(c)
    with subprocess.Popen(
        [str(binary), "login"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    ) as proc:
        assert proc.stdout and proc.stdin
        try:
            output = b""
            answered = False
            deadline = time.monotonic() + 450
            with selectors.DefaultSelector() as sel:
                sel.register(proc.stdout, selectors.EVENT_READ)
                while True:
                    if not sel.select(max(0, deadline - time.monotonic())):
                        raise SyncError("Tidaler sign-in timed out. Please try again.")
                    chunk = os.read(proc.stdout.fileno(), 8192)
                    if not chunk:
                        break
                    output = (output + chunk)[-32768:]
                    if not answered:
                        match = re.search(
                            rb"https://login\.tidal\.com/authorize\?[^\s]+(?=\s)", output
                        )
                        if match:
                            proc.stdin.write(_respond(match[0].decode("ascii")))
                            proc.stdin.flush()
                            answered = True
            if (
                proc.wait(timeout=10)
                or not (b"You are logged in." in output or b"The login was successful." in output)
                or TidalerSettings.load().token_state() != "present"
            ):
                raise SyncError("Tidaler didn’t confirm the login. Sign in again in Audio files.")
        finally:
            if proc.poll() is None:
                proc.kill()


def arguments(c: Config, mirrors: bool, approved: dict[str, Any] | None = None) -> list[str]:
    """Only expose the two documented destination profiles to the GUI."""
    args = ["run", "--desktop"]
    if not mirrors:
        args.append("--no-tidal")
    if c.library == "rekordbox":
        args.append("--no-music")
    if approved is not None:
        args.extend(
            [
                "--reviewed-input",
                approved["input_id"],
                "--reviewed-files",
                approved["files_id"],
                "--apply-download",
            ]
        )
        if mirrors:
            args.append("--apply-tidal")
        if c.library == "music":
            args.extend(["--apply-music", "--archive-imported"])
        else:
            args.append("--rekordbox-xml")
    return args
