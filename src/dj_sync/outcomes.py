"""Per-song outcome of a sync, in words a DJ understands.

For every track in every mapped playlist: is it ready to play (downloaded and converted, or
already owned), and if not, why not. Reads the ledger only; writes one report file.
"""

import time
from pathlib import Path
from typing import Any

from .acquire import MAX_ATTEMPTS
from .db import Ledger
from .storage import atomic_text, save_json

# match status → plain reason when nothing was downloaded
MATCH_REASONS = {
    "unmatched": "Not on TIDAL (no matching recording found)",
    "ambiguous": "Several TIDAL versions look alike; needs you to pick one (review page)",
    "unavailable": "Spotify can't play it in your country, or it's a local/podcast item",
    "error": "TIDAL search failed for this track; it will be retried next run",
    "skipped": "You chose to skip it",
}
# download status → plain reason
DOWNLOAD_REASONS = {
    "unavailable": "On TIDAL's catalog but TIDAL won't serve the file (withdrawn or region-locked)",
    "failed": "Tidaler didn't deliver the file; it will be retried next run",
    "corrupt": "Downloaded file had the wrong length; it will be retried next run",
    "review": "TIDAL sent a different release of the same recording; check it on the review page",
}
EXHAUSTED_REASON = f"Tidaler failed {MAX_ATTEMPTS} times; not retried automatically"
POSSIBLY_OWNED_REASON = (
    "Probably already in your library, but the match is uncertain; check by hand"
)


def _track(c: Any, spotify_id: str) -> int | None:
    row = c.execute(
        "SELECT track_id FROM service_tracks WHERE service='spotify' AND service_id=?",
        (spotify_id,),
    ).fetchone()
    return int(row[0]) if row else None


def classify(c: Any, row: dict[str, Any]) -> tuple[str, str]:
    """(outcome, reason). Outcome is 'ready', 'waiting' or 'not_available'."""
    src = row["source"]
    status = row["match"]["status"]
    track_id = _track(c, src["id"])
    if track_id is not None:
        owned = c.execute(
            "SELECT 1 FROM local_assets WHERE track_id=? LIMIT 1", (track_id,)
        ).fetchone()
        download = c.execute(
            "SELECT status, attempts FROM downloads WHERE track_id=? ORDER BY "
            "CASE status WHEN 'imported' THEN 0 WHEN 'converted' THEN 1 "
            "WHEN 'downloaded' THEN 2 ELSE 3 END LIMIT 1",
            (track_id,),
        ).fetchone()
        if download and download[0] in ("converted", "imported"):
            return "ready", "Downloaded and converted"
        if owned:
            return "ready", "Already in your library"
        detected = c.execute(
            "SELECT status FROM sync_status WHERE track_id=? AND stage='local_file_detected'",
            (track_id,),
        ).fetchone()
        if detected and detected[0] == "possibly_found":
            return "not_available", POSSIBLY_OWNED_REASON
        if download and download[0] == "downloaded":
            return "waiting", "Downloaded; conversion failed or not run yet (see the run report)"
        if download and download[0] in ("failed", "corrupt"):
            if int(download[1] or 0) >= MAX_ATTEMPTS:
                return "not_available", EXHAUSTED_REASON
            return "waiting", DOWNLOAD_REASONS[download[0]]
        if download and download[0] in DOWNLOAD_REASONS:
            outcome = "not_available" if download[0] == "unavailable" else "waiting"
            return outcome, DOWNLOAD_REASONS[download[0]]
    if status == "local":
        return "ready", "You marked it as already owned"
    if status == "matched":
        return "waiting", "Found on TIDAL; not downloaded yet (per-run limit, or download not run)"
    reason = MATCH_REASONS.get(status, f"Unresolved ({status})")
    outcome = "not_available" if status in ("unmatched", "unavailable") else "waiting"
    if status == "skipped":
        outcome = "not_available"
    return outcome, reason


def build_outcomes(ledger: Ledger, mappings: dict[str, str]) -> dict[str, Any]:
    c = ledger.connection
    songs: dict[str, dict[str, Any]] = {}
    never_synced: list[str] = []
    for playlist_id in mappings:
        latest = ledger.latest_complete_report(playlist_id)
        if not latest:
            never_synced.append(playlist_id)
            continue
        report = latest[2]
        name = report["playlist"]["name"]
        for row in report["rows"]:
            src = row["source"]
            if not src:
                continue
            entry = songs.get(src["id"])
            if entry is None:
                outcome, reason = classify(c, row)
                entry = songs[src["id"]] = {
                    "spotify_id": src["id"],
                    "song": f"{', '.join(src['artists'])} — {src['title']}",
                    "outcome": outcome,
                    "reason": reason,
                    "playlists": [],
                }
            if name not in entry["playlists"]:
                entry["playlists"].append(name)
    rows = sorted(songs.values(), key=lambda s: (s["outcome"], s["reason"], s["song"].casefold()))
    counts = {
        k: sum(1 for s in rows if s["outcome"] == k) for k in ("ready", "waiting", "not_available")
    }
    return {
        "generated_at": time.time(),
        "total": len(rows),
        "counts": counts,
        "songs": rows,
        "never_synced": never_synced,
    }


def summary_lines(result: dict[str, Any], limit: int = 25) -> list[str]:
    """The few lines an agent relays to the person: counts, then what didn't make it."""
    n = result["counts"]
    lines = [
        f"{n['ready']} of {result['total']} songs are ready to play.",
        f"{n['waiting']} still in progress, {n['not_available']} can't be downloaded.",
    ]
    missing = [s for s in result["songs"] if s["outcome"] != "ready"]
    for s in missing[:limit]:
        lines.append(f"- {s['song']}: {s['reason']}")
    if len(missing) > limit:
        lines.append(f"- … and {len(missing) - limit} more in the full report.")
    if result["never_synced"]:
        lines.append(f"{len(result['never_synced'])} mapped playlist(s) were never synced.")
    return lines


def write_outcomes(directory: Path, result: dict[str, Any]) -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(result["generated_at"]))
    stem = directory / f"songs-{stamp}"
    save_json(stem.with_suffix(".json"), result)
    n = result["counts"]
    lines = [
        "# Song status",
        "",
        f"Ready: {n['ready']} · In progress: {n['waiting']} · Can't download: "
        f"{n['not_available']} · Total: {result['total']}",
        "",
    ]
    for outcome, heading in (("not_available", "Can't download"), ("waiting", "In progress")):
        group = [s for s in result["songs"] if s["outcome"] == outcome]
        if not group:
            continue
        lines.extend([f"## {heading} ({len(group)})", ""])
        lines.extend(f"- {s['song']}: {s['reason']} ({', '.join(s['playlists'])})" for s in group)
        lines.append("")
    atomic_text(stem.with_suffix(".md"), "\n".join(lines))
    return stem.with_suffix(".md")
