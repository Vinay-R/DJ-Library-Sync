"""Import FLAC originals selected in Finder and prepare verified DJ copies."""

import filecmp
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mutagen.flac import FLAC

from .acquire import _convert_one
from .config import OUTPUT_FORMATS, Config
from .errors import SyncError
from .local_library import LocalFile

# Finder and the user's file provider handle authorization and cloud placeholders.
# Keep the absolute source paths on the Mac side of the GUI.
FILE_PICKER = """
const app = Application.currentApplication();
app.includeStandardAdditions = true;
app.activate();
let paths = [];
try {
  const files = app.chooseFile({
    withPrompt: "Choose FLAC files from your Mac or connected cloud drive",
    multipleSelectionsAllowed: true
  });
  paths = files.map(p => p.toString());
} catch (e) {
  if (e.errorNumber !== -128) throw e;
}
JSON.stringify(paths);
"""


def choose_files() -> list[Path]:
    result = subprocess.run(
        ["/usr/bin/osascript", "-l", "JavaScript", "-e", FILE_PICKER],
        text=True,
        capture_output=True,
        timeout=600,
    )
    if result.returncode:
        raise SyncError("Couldn’t open Finder. Try choosing the folder instead.")
    return [Path(name) for name in json.loads(result.stdout)]


def encoder(config: Config) -> str | None:
    bundled = Path(getattr(sys, "_MEIPASS", "")) / "audio-tools" / "ffmpeg"
    if getattr(sys, "frozen", False) and bundled.is_file():
        return str(bundled)
    return shutil.which(config.ffmpeg_bin)


def scan_roots(config: Config) -> list[Path]:
    """Include converted files once, even with overlapping reference folders."""
    roots = list(config.music_dirs)
    if config.aiff_dir.is_dir():
        roots.append(config.aiff_dir)
    result: list[Path] = []
    for root in sorted({p.resolve() for p in roots}, key=lambda p: len(p.parts)):
        if not any(root.is_relative_to(parent) for parent in result):
            result.append(root)
    return result


def usable_files(config: Config, files: list[LocalFile]) -> list[LocalFile]:
    """If the library includes both folders, prefer the finished copy over its FLAC."""
    originals = config.originals_dir.resolve()
    finished = config.aiff_dir.resolve()
    available = {Path(file.path) for file in files}
    result = []
    for file in files:
        path = Path(file.path)
        if path.suffix.lower() == ".flac":
            if config.library == "music":
                continue
            if path.is_relative_to(originals):
                copy = finished / path.relative_to(originals).with_suffix(
                    OUTPUT_FORMATS[config.output_format]
                )
                if copy in available:
                    continue
        result.append(file)
    return result


@dataclass(frozen=True)
class Item:
    source: Path
    original: Path
    finished: Path
    size: int
    modified: int

    @property
    def transfer(self) -> bool:
        return self.source != self.original


def prepare(config: Config, sources: list[Path], folder: Path | None = None) -> list[Item]:
    """Only stat files during the preview. Opening a cloud file may download it."""
    originals = config.originals_dir.resolve()
    finished = config.aiff_dir.resolve()
    if originals.is_relative_to(finished) or finished.is_relative_to(originals):
        raise SyncError(
            "Use separate folders for originals and finished tracks, one outside the other."
        )
    if folder:
        if not folder.is_dir():
            raise SyncError("Choose an existing folder of FLAC files.")
        folder = folder.resolve()
        sources = sorted(folder.rglob("*"))
    items = []
    for path in sources:
        if path.suffix.lower() != ".flac" or path.is_symlink() or not path.is_file():
            continue
        source = path.resolve()
        if source.is_relative_to(finished):
            continue
        if source.is_relative_to(originals):
            relative = source.relative_to(originals)
        elif folder:
            relative = source.relative_to(folder)
        else:
            relative = Path(source.name)
        dest = originals / relative
        target = finished / relative.with_suffix(OUTPUT_FORMATS[config.output_format])
        info = path.stat()
        items.append(Item(source, dest, target, info.st_size, info.st_mtime_ns))
    if not items:
        raise SyncError(
            "No FLAC files found. Choose your originals or a connected folder with FLAC files."
        )
    return items


def _destination(root: Path, path: Path) -> None:
    if path.parent.resolve() != path.parent or not path.is_relative_to(root.resolve()):
        raise SyncError("Choose a storage folder without redirected subfolders.")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise SyncError("This filename is a shortcut. Choose another location.")


def _publish(staged: Path, dest: Path) -> None:
    """Create exclusively, including on external drives without hard links."""
    try:
        os.link(staged, dest)
    except FileExistsError:
        raise SyncError("A file with that name already exists.") from None
    except OSError:
        with staged.open("rb") as src, dest.open("xb") as dst:
            try:
                shutil.copyfileobj(src, dst)
                dst.flush()
                os.fsync(dst.fileno())
            except OSError:
                dest.unlink(missing_ok=True)
                raise


def process(config: Config, item: Item, convert: bool) -> dict[str, Any]:
    result: dict[str, Any] = {"name": item.source.name, "copied": False, "converted": False}
    try:
        if item.source.is_symlink() or item.source.resolve() != item.source:
            raise SyncError("Source changed. Choose it again.")
        info = item.source.stat()
        if (info.st_size, info.st_mtime_ns) != (item.size, item.modified):
            raise SyncError("Source changed. Choose it again.")
        if item.transfer:
            _destination(config.originals_dir, item.original)
            if item.original.exists():
                if not filecmp.cmp(item.source, item.original, shallow=False):
                    raise SyncError("A different original has this name. Choose another folder.")
            else:
                with tempfile.TemporaryDirectory(dir=item.original.parent) as tmp:
                    temp = Path(tmp) / "copy.flac"
                    shutil.copyfile(item.source, temp)
                    FLAC(temp)
                    if not filecmp.cmp(item.source, temp, shallow=False):
                        raise SyncError("Copy could not be verified. Try again.")
                    _publish(temp, item.original)
                result["copied"] = True
        if not convert:
            return result
        binary = encoder(config)
        if not binary:
            raise SyncError("The converter is missing. Reopen the packaged Mac app.")
        _destination(config.aiff_dir, item.finished)
        if item.finished.exists():
            result["skipped"] = "Output already exists. Kept it unchanged."
            return result
        with tempfile.TemporaryDirectory(dir=item.finished.parent) as tmp:
            target = Path(tmp) / item.finished.name
            reason = _convert_one(
                item.original, target, Path(tmp) / "audio.part", binary, 48000, config.output_format
            )
            if reason:
                raise SyncError(reason)
            _publish(target, item.finished)
        result["converted"] = True
    except SyncError as exc:
        result["error"] = str(exc)
    except subprocess.TimeoutExpired:
        result["error"] = "Conversion timed out. Try this file again."
    except OSError:
        result["error"] = "Check cloud access, available space and folder permissions."
    except Exception:
        result["error"] = "Couldn’t read this FLAC file. Check the original."
    return result
