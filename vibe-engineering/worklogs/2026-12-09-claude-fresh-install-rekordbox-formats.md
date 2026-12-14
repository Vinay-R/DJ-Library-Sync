# 2026-12-09 — claude — Fresh installs for newcomers, rekordbox XML, format choice, song status

Session ran 2026-12-06 → 2026-12-09 (cloud, from the phone). PR #1 merged as `cce9931`.

## Goal

A friend of the user tried a fresh install with their own Claude Code and gave up. Find what
blocks a newcomer setting this up "mindlessly" with an agent, fix it, and make the agent talk
to a DJ, not a developer.

## Diagnosis (why the friend failed)

1. The repo told the agent it was mid-project: `vibe-engineering/` and `docs/` describe the
   user's 48 playlists, paths and Tidaler settings. An agent reading them assumes a working
   install. Nothing said "fresh install? start here".
2. Hidden prerequisites: Spotify Development Mode needs Premium (since 2026-02) and allows 5
   users per app; a new TIDAL app may refuse user login ("error 1002"); Tidaler's defaults are
   lossy AAC (`quality_audio=HIGH`) into `~/download`, and lossy files never convert.
3. Tidaler needs Python 3.12/3.13; macOS's `python3` is 3.9. Existing GUI installs share
   `~/.config/tidaler` and were never detected.
4. Assumed Music.app. rekordbox-only people hit `run` stopping at `music_index` and got
   nothing usable even with `--no-music`.
5. Playlist keys had to be bare IDs; config errors didn't name the key at fault.

## What shipped (7 commits on `claude/wizardly-wright-hsj4dz`, merged via PR #1)

- `CLAUDE.md` (new): which situation you're in (fresh install → README agent guide only;
  maintenance → STATUS → ARCHITECTURE → decisions INDEX), talking rules (<60 words, one
  question, three-line steps, no JSON), hard rules 1-12.
- README "Setup guide for AI agents": a verbatim 5-question briefing (Premium, paid TIDAL,
  Music.app or rekordbox, existing Tidaler, folders) + a default line for format and FLACs.
- `config.py`: playlist keys accept IDs, URIs, links; `rekordbox_xml`, `output_format`,
  `delete_originals`; errors name the key.
- `acquire.py`: lossless gate with a one-line fix; `tidaler_installs()`; four output formats
  (aiff/wav/alac/flac); opt-in FLAC deletion, only after readback, only tool downloads.
- `outcomes.py` (new) + `dj-sync songs`: every song ready / in progress / can't download with
  a plain reason; `tell_the_person` lines the agent relays verbatim; report file per run.
- `rekordbox.py` (new) + `rekordbox export` + `run --no-music --rekordbox-xml`.
- `doctor`: `paths`, `tidaler.found`, `tidaler.fixes`, `music_app.folders_confirmed`.
- `tools/setup-tidaler.sh`: finds Homebrew Python 3.13/3.12, prints the `cfg` lines.

## Review (PR #1) — 9 findings, all fixed in `2ddc65d`

Review-status reason was wrong; `possibly_found` tracks showed as "waiting" though downloads
skip them; a "will retry" promise past `MAX_ATTEMPTS`; FLAC unlinked before the converted
row committed (now: commit, then delete, then NULL `flac_path`); `convert` demanded Tidaler
settings; `_deletable(None)` defaulted open; unhashable playlist value crashed validation;
read-only ledger connection leaked; the briefing contradicted the one-question rule.

## Verified

307 offline tests, Ruff, format and mypy green before merge. **Nothing verified live**: no
Mac in this session. Not seen on a real machine: rekordbox importing the XML, alac/wav/flac
outputs in Music.app/rekordbox, FLAC deletion, the briefing flow with a real newcomer.

## Decisions

| Decision | Why |
|---|---|
| Fresh installs read CLAUDE.md + README, never vibe-engineering | The project history misleads a new agent |
| rekordbox via XML, never master.db | Supported import path; the person clicks |
| Delete FLACs only on explicit yes | Irreversible; INV-2 |
| Per-song status relayed verbatim | Person asked "how many made it, which didn't, why" |

## Next

- The friend retries from a fresh clone (message drafted for the user). That is the live test:
  watch for where the briefing or a step confuses them.
- One live rekordbox XML import on a Mac; one `--max-writes 1` FLAC-deletion ramp.
- Known rough edges: folder names "Nu DJ Vibes"/"Nu Vibes Vibes" are hardcoded; `aiff_dir`
  is misnamed now; no TIDAL device-code login fallback.
