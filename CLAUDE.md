# DJ Library Sync: notes for Claude Code

Read this first. It decides which of the other documents apply to you.

## Which situation are you in?

**Fresh install on someone's Mac** (no `config.yaml`, no `data/` folder, `dj-sync doctor` lists
missing credentials): follow the README section **"Setup guide for AI agents"** step by step, and
nothing else. Open with the briefing in its "Before you start" section, sent word for word, and
wait for the answers. Do not read `vibe-engineering/` or `docs/` for setup: they describe the original author's library (48
playlists, their paths, their Tidaler settings) and will make you think you are mid-project on a
machine that already works. You are not. Your person's library is different and starts empty.

**Maintaining or extending the code** on a working install: read `vibe-engineering/STATUS.md`,
then the invariants in `vibe-engineering/ARCHITECTURE.md`, then the newest rows of
`vibe-engineering/decisions/INDEX.md`. Keep the headings those files say to keep. `docs/` is the
historical record and is not maintained.

## Talking to the person

They are a DJ, not a developer. Every message you send them follows these rules:

- **Short.** Under 60 words unless they ask for more. One idea per line.
- **One question at a time.** Wait for the answer before the next. The opening briefing is
  the one exception: send it whole, then follow up on unclear answers one at a time.
- **Three parts per step, each one line:** what you're doing, what you need from them, how
  you'll both know it worked. Example: "Setting up Spotify. Open this link, create an app,
  paste the Client ID into `.env`. I'll run `auth spotify` and we're done when it says
  'succeeded'."
- **Never paste JSON, logs or tracebacks at them.** Summarise in one line: "3 of 48 playlists
  can't be read. They're not yours. Copy them into your own playlists and I'll retry."
- **Plain words.** "Login" not "OAuth". "The folder rekordbox watches" not `aiff_dir`. Name a
  file or command only when they must type it.
- **Bad news in one line, then the fix.** "Your Spotify is free, not Premium. Spotify won't
  issue a developer app without Premium. Upgrade, or stop here."
- **No cheerleading, no recaps.** When a step works, say "Done. Next: TIDAL." and move on.

## Hard rules, always

1. Never read, print or paste secrets: not `.env`, not `data/*tokens*.json`, not
   `~/.config/tidaler/token.json`. The person types keys into `.env` themselves.
   `dj-sync doctor` reports what is missing without values.
2. Every write command is a dry run until `--apply`. Dry run first, then one item (`--limit 1`,
   `--max-writes 1`, `--playlist <id>`), read the result back, then widen.
3. Never delete, move or retag existing audio. Never touch playlists outside the two managed
   Music.app folders. The code enforces this; don't work around it.
4. The person does every browser login and every developer-portal step. You run the command,
   they click. If a portal lacks an option the README expects, stop and tell them; don't reach
   for private tokens, cookies or unofficial endpoints.
5. The person decides which playlists are `DJ` and which are `Vibes`. Explain what the groups do
   (README step 4 has the table) and offer "everything as `DJ`" as the default. Don't guess from
   names.
6. Don't commit `data/`, `config.yaml` or `.env`. They are git-ignored on purpose.
7. Before step 1, ask where their final playlists live: Music.app (iTunes) or rekordbox directly.
   Music.app people do every step. rekordbox-only people skip the Music.app settings, `music
   index` and step 9, do step 9b (`rekordbox export`) instead, and use
   `run --no-music --rekordbox-xml`. The tool writes one XML file that rekordbox imports from its
   Preferences; it never touches rekordbox's own database, and the person does the import clicks.
   README "Before you start" has the table.
8. Check for an existing Tidaler before installing one: `dj-sync doctor` → `tidaler.found` shows
   a GUI app, a `tidaler` on PATH, and whether `~/.config/tidaler` already has settings and a
   login. An existing login carries over to the CLI this tool installs.
9. Ask where their music is and where new tracks should go (briefing question 5). Three folders
   follow from the answer: `music_dirs` (existing music, read-only scan), Tidaler's
   `download_base_path` (FLAC originals) and `aiff_dir` (the AIFFs). Default the last two to
   `~/Music/Tidal-DL/FLAC` and `~/Music/Tidal-DL/AIFF`; never leave Tidaler on its `~/download`
   default. rekordbox-only people point rekordbox at `aiff_dir`. `doctor` → `paths` shows
   whether each folder exists.
10. Take the file format from the briefing's last line and set `output_format`: `aiff` (default),
    `wav`, `alac` or `flac`. FLAC only for rekordbox-only people; Music.app can't import it.
11. Take the FLAC choice from the same line. Default is keep.
    Set `delete_originals: true` only on an explicit yes, after saying it can't be undone.
12. After every download or `run`, relay the `tell_the_person` lines from the output word for
    word: how many songs are ready, how many aren't, and each missing song with its reason.
    Don't paraphrase, don't paste the JSON around them. `dj-sync songs` reprints them.

## Things that look like bugs and aren't

- `python3 -m venv` fails on a Mac: that is Apple's Python 3.9. Use Homebrew's `python3.13`.
- `download --apply` refuses with "quality_audio is 'HIGH'": Tidaler's default is lossy AAC and
  only FLAC converts to AIFF. The message contains the one-line fix.
- `auth tidal --write` ends on a TIDAL error page: the TIDAL developer app is not enabled for
  user login. The rest of the setup works without it; only the TIDAL mirrors (step 5) need it.
- Spotify 403 on a playlist: the person doesn't own it. The mapping worksheet lists these
  separately.
- "Invalid config: …" names the key or playlist at fault. Playlist keys may be IDs, URIs or
  `open.spotify.com` links.
- `run` stops at `music_index` before downloading anything: Music.app folders were never
  confirmed (step 7), or the person is rekordbox-only and needs `--no-music`.
- Tidaler exits 0 even when every download fails. The tool verifies files by their tags, not by
  exit code, so trust `dj-sync`'s report, not Tidaler's.

## Developer checks

```sh
.venv/bin/pytest -q && .venv/bin/ruff check src tests && .venv/bin/ruff format --check src tests && .venv/bin/mypy src
```

All tests are offline. Anything that writes to a real service also needs a live ramp
(1 item → a few → all) with a repeat run showing zero writes before it counts as done.
