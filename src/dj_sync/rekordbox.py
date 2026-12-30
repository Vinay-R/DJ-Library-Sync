"""rekordbox XML export: the mapped playlists as a tree rekordbox imports from its XML bridge.

rekordbox reads one XML file chosen under Preferences → Advanced → Database → "rekordbox xml".
The file then appears as a node in the browser tree; the person right-clicks a playlist there
and chooses "Import Playlist". This module only writes that file. It never touches
rekordbox's own database, and it lists only audio files that exist on disk.
"""

import time
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

import mutagen

from . import __version__
from .config import DESTINATIONS
from .db import Ledger
from .storage import atomic_text

PRODUCT = {"Name": "DJ Library Sync", "Version": __version__, "Company": ""}
KINDS = {
    ".aiff": "AIFF File",
    ".aif": "AIFF File",
    ".flac": "FLAC File",
    ".m4a": "M4A File",
    ".mp4": "M4A File",
    ".mp3": "MP3 File",
    ".wav": "WAV File",
}
STARS_TO_RATING = {0: 0, 1: 51, 2: 102, 3: 153, 4: 204, 5: 255}
NEXT_STEPS = (
    "In rekordbox: Preferences → Advanced → Database → rekordbox xml → Imported Library: "
    "choose this file. Then expand 'rekordbox xml' in the browser tree, right-click a "
    "playlist and choose 'Import Playlist'. Re-run this export after every sync; rekordbox "
    "re-reads the file when the node is refreshed."
)


def location(path: Path) -> str:
    """rekordbox's own spelling: file://localhost + percent-encoded absolute path."""
    from urllib.parse import quote

    return "file://localhost" + quote(str(path), safe="/")


def file_facts(path: Path, fallback_ms: int | None) -> dict[str, Any]:
    """Size, length, sample rate and bit rate read from the file; never from the network."""
    stat = path.stat()
    facts: dict[str, Any] = {
        "Size": stat.st_size,
        "Kind": KINDS.get(path.suffix.lower(), f"{path.suffix.lstrip('.').upper()} File"),
        "DateAdded": time.strftime("%Y-%m-%d", time.localtime(stat.st_mtime)),
        "TotalTime": int(round((fallback_ms or 0) / 1000)),
        "SampleRate": 0,
        "BitRate": 0,
    }
    try:
        audio = mutagen.File(path)
    except Exception:  # noqa: BLE001 - an unreadable file still gets a Location and a length
        audio = None
    info = getattr(audio, "info", None)
    if info is not None:
        if getattr(info, "length", 0):
            facts["TotalTime"] = int(round(float(info.length)))
        facts["SampleRate"] = int(getattr(info, "sample_rate", 0) or 0)
        bitrate = int(getattr(info, "bitrate", 0) or 0)
        facts["BitRate"] = bitrate // 1000 if bitrate > 10000 else bitrate
    return facts


def resolve_file(c: Any, track_id: int | None) -> tuple[Path | None, str]:
    """The file rekordbox should point at for a track, and how it was chosen.

    Order: the copy Music.app owns (a verified import), then the AIFF this tool converted,
    then a file the local scan found. Only files that exist on disk count.
    """
    if track_id is None:
        return None, "unknown_track"
    queries = (
        (
            "music",
            "SELECT path FROM local_assets WHERE track_id=? AND music_persistent_id IS NOT NULL "
            "ORDER BY path",
        ),
        (
            "converted",
            "SELECT aiff_path FROM downloads WHERE track_id=? AND aiff_path IS NOT NULL "
            "AND status IN ('converted','imported') ORDER BY aiff_path",
        ),
        (
            "scan",
            "SELECT path FROM local_assets WHERE track_id=? AND music_persistent_id IS NULL "
            "ORDER BY path",
        ),
    )
    for how, sql in queries:
        for (candidate,) in c.execute(sql, (track_id,)):
            path = Path(candidate)
            if path.is_file():
                return path, how
    return None, "no_file"


def _rating(c: Any, track_id: int | None) -> int:
    if track_id is None:
        return 0
    row = c.execute(
        "SELECT e.stars FROM energy_choices e JOIN local_assets a "
        "ON a.music_persistent_id=e.music_id WHERE a.track_id=? "
        "ORDER BY e.decided_at DESC LIMIT 1",
        (track_id,),
    ).fetchone()
    return STARS_TO_RATING.get(int(row[0]), 0) if row else 0


def build_export(ledger: Ledger, mappings: dict[str, str]) -> dict[str, Any]:
    """Collection + playlist tree from the ledger. Reads files' headers; writes nothing."""
    c = ledger.connection
    collection: dict[str, dict[str, Any]] = {}
    playlists: list[dict[str, Any]] = []
    totals = {"playlists": 0, "entries": 0, "missing": 0, "skipped_playlists": 0}
    for playlist_id, group in mappings.items():
        latest = ledger.latest_complete_report(playlist_id)
        if not latest:
            totals["skipped_playlists"] += 1
            playlists.append(
                {
                    "spotify_id": playlist_id,
                    "group": group,
                    "name": None,
                    "keys": [],
                    "missing": [],
                    "reason": "never synced: run `dj-sync sync --mapped` first",
                }
            )
            continue
        report = latest[2]
        keys: list[str] = []
        missing: list[dict[str, Any]] = []
        for row in report["rows"]:
            src = row["source"]
            if not src:
                continue
            track_row = c.execute(
                "SELECT track_id FROM service_tracks WHERE service='spotify' AND service_id=?",
                (src["id"],),
            ).fetchone()
            track_id = track_row[0] if track_row else None
            path, how = resolve_file(c, track_id)
            if path is None:
                status = row["match"]["status"]
                missing.append(
                    {
                        "spotify_id": src["id"],
                        "title": src["title"],
                        "artists": list(src["artists"]),
                        "why": "not downloaded yet" if status == "matched" else status,
                    }
                )
                continue
            key = str(path)
            if key not in collection:
                facts = file_facts(path, src.get("duration_ms"))
                year = str(src.get("album_release_date") or "")[:4]
                collection[key] = {
                    "Name": src["title"],
                    "Artist": ", ".join(src["artists"]),
                    "Album": src.get("album_title") or "",
                    "Year": year if year.isdigit() else "",
                    "Comments": f"ISRC {src['isrc']}" if src.get("isrc") else "",
                    "Rating": _rating(c, track_id),
                    "Location": location(path),
                    "source": how,
                    **facts,
                }
            keys.append(key)
        totals["playlists"] += 1
        totals["entries"] += len(keys)
        totals["missing"] += len(missing)
        playlists.append(
            {
                "spotify_id": playlist_id,
                "group": group,
                "name": report["playlist"]["name"],
                "keys": keys,
                "missing": missing,
            }
        )
    ordered = sorted(collection)
    ids = {path: index + 1 for index, path in enumerate(ordered)}
    return {
        "collection": [{"TrackID": ids[p], **collection[p]} for p in ordered],
        "ids": ids,
        "playlists": playlists,
        "totals": {**totals, "tracks": len(ordered)},
    }


def render_xml(export: dict[str, Any], names: dict[str, str] | None = None) -> str:
    root = ET.Element("DJ_PLAYLISTS", Version="1.0.0")
    ET.SubElement(root, "PRODUCT", dict(PRODUCT))
    collection = ET.SubElement(root, "COLLECTION", Entries=str(len(export["collection"])))
    for track in export["collection"]:
        ET.SubElement(
            collection,
            "TRACK",
            TrackID=str(track["TrackID"]),
            Name=track["Name"],
            Artist=track["Artist"],
            Composer="",
            Album=track["Album"],
            Grouping="",
            Genre="",
            Kind=track["Kind"],
            Size=str(track["Size"]),
            TotalTime=str(track["TotalTime"]),
            DiscNumber="0",
            TrackNumber="0",
            Year=track["Year"],
            AverageBpm="0.00",
            DateAdded=track["DateAdded"],
            BitRate=str(track["BitRate"]),
            SampleRate=str(track["SampleRate"]),
            Comments=track["Comments"],
            PlayCount="0",
            Rating=str(track["Rating"]),
            Location=track["Location"],
            Remixer="",
            Tonality="",
            Label="",
            Mix="",
        )
    tree = ET.SubElement(root, "PLAYLISTS")
    groups: dict[str, list[dict[str, Any]]] = {}
    for playlist in export["playlists"]:
        if playlist["name"] is not None:
            groups.setdefault(playlist["group"], []).append(playlist)
    root_node = ET.SubElement(tree, "NODE", Type="0", Name="ROOT", Count=str(len(groups)))
    ids = export["ids"]
    destinations = names or DESTINATIONS
    for group in destinations:
        if group not in groups:
            continue
        folder = ET.SubElement(
            root_node,
            "NODE",
            Type="0",
            Name=destinations[group],
            Count=str(len(groups[group])),
        )
        seen: dict[str, int] = {}
        for playlist in groups[group]:
            name = playlist["name"]
            seen[name] = seen.get(name, 0) + 1
            if seen[name] > 1:  # rekordbox merges same-named siblings; keep them apart
                name = f"{name} ({playlist['spotify_id'][:6]})"
            node = ET.SubElement(
                folder,
                "NODE",
                Type="1",
                Name=name,
                KeyType="0",
                Entries=str(len(playlist["keys"])),
            )
            for key in playlist["keys"]:
                ET.SubElement(node, "TRACK", Key=str(ids[key]))
    ET.indent(root, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def write_rekordbox_xml(ledger: Ledger, mappings: dict[str, str], out: Path) -> dict[str, Any]:
    """Build and write the XML. The only file touched is `out`."""
    export = build_export(ledger, mappings)
    atomic_text(out, render_xml(export, ledger.destinations), private_parent=False)
    return {
        **export["totals"],
        "by_source": {
            how: sum(1 for t in export["collection"] if t["source"] == how)
            for how in ("music", "converted", "scan")
        },
        "missing_by_playlist": {
            p["name"] or p["spotify_id"]: [
                f"{', '.join(m['artists'])} — {m['title']}" for m in p["missing"]
            ]
            for p in export["playlists"]
            if p["missing"] or p.get("reason")
        },
        "skipped": {p["spotify_id"]: p["reason"] for p in export["playlists"] if p.get("reason")},
        "file": str(out.resolve()),
        "next": NEXT_STEPS,
        "writes_performed": 0,
    }
