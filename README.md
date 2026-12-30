# DJ Library Sync

DJ Library Sync is a **standalone Mac app** that turns your Spotify playlists into a
DJ library in Music or rekordbox. Choose your folders, preview changes and sync
playlists to TIDAL from one window.

**[Download DJ Library Sync for Mac](https://github.com/Vinay-R/DJ-Library-Sync/releases/latest/download/DJ-Library-Sync-arm64.zip)** · Apple silicon (M-series), macOS 12 or later · [Release notes](https://github.com/Vinay-R/DJ-Library-Sync/releases/latest)

## Install on your Mac

1. Open **Downloads** and double-click **DJ-Library-Sync-arm64.zip** if your browser hasn’t already unzipped it.
2. Drag **DJ Library Sync** into **Applications**.
3. Open **Applications** and double-click **DJ Library Sync**. If macOS asks you to confirm, click **Open**.

**Already using v0.1.3 or earlier?** Quit the app, follow the steps above one last time
and choose **Replace**. Your settings and playlist assignments stay on this Mac.

**Automatic updates** are on by default from v0.1.4. While open, the app checks
GitHub about once a day, downloads signed updates in the background and installs
them when you quit. Let any active sync finish before quitting. If macOS asks for
permission, approve the update. You can also choose **DJ Library Sync → Check for
Updates…** or turn off **Update Automatically** in the same menu. From v0.1.5,
open **Setup help** to see the installed version.

Apple has notarized this signed app. You don’t need Terminal or a coding agent.
Setup and sync run in the app. Only Spotify and TIDAL sign-in and consent open
your browser automatically. The **Accounts** step also gives you links to copy into
your browser for one-time developer setup.

**First sync** — Have your Spotify Premium and TIDAL accounts ready. The **Accounts**
step walks you through creating your developer apps and finding the keys. Choose which
playlists to sync, then open **Review & sync** and click **Preview sync** before making changes.

**Next time** — Open the app and go straight to **Review & sync**. Your settings stay on this Mac.

<details>
<summary><strong>Walk through all six setup steps</strong></summary>

1. Choose Music or rekordbox. Name your first playlist folder. Use **+ Add folder**
   for each additional folder. In Music, create each one with the same name under
   File → New → Playlist Folder. You can remove an unused folder from setup with **×**.
   Reassign its playlists or choose **Skip** first. This leaves the folder in Music intact.
2. Select your existing music folders. You can use **Choose**, type a path, or create
   new storage folders on the review screen. Scans only read existing audio.
3. In **Accounts**, follow the numbered **Spotify** and **TIDAL** guides. Use
   **Copy Spotify dashboard link** or **Copy TIDAL dashboard link** and paste the link
   in your browser for one-time developer setup. Use **Copy address** for each
   service’s own redirect URI. Paste only the Spotify Client ID. For TIDAL, paste the Client ID and
   Client Secret from the same app. Connect each account and use **Having trouble**
   for help with redirects, credentials and permissions. You can save settings before signing in.
4. In **Playlists**, choose **Load from Spotify** or **Add a playlist by link**.
   Both menus use the folder names you entered in **Your library**. You can go back
   there to add or rename folders. Renaming a folder keeps its playlist assignments.
   To include TIDAL mirrors, choose **Authorize TIDAL playlists**. New mirrors use
   `Folder name / Playlist name`. If you rename a folder, the app shows the existing
   TIDAL title below the new label and keeps syncing to that same playlist.
5. In **Audio files**, quit any separate Tidaler app. Choose **Set up Tidaler** if
   shown. This updates shared Tidaler settings for the originals folder, lossless
   quality and filenames with track IDs. Choose **Sign in to Tidaler** and finish
   in your browser. Paste the final page address into the private Mac dialog, even
   if the page says “Oops”. Keep that address private. This login is separate from
   TIDAL developer access. For your own FLAC files, you can also use Finder import.
6. In **Review & sync**, create any missing folders. For Music, check and confirm
   your playlist folders. Select **Full sync with Tidaler and conversion** and decide
   whether to add missing tracks to TIDAL playlists. Choose **Preview sync**.
   Review the queue, batch limit and destinations. Only approve tracks you have
   permission to download. **Run full sync** runs the existing `dj-sync run` command
   with the selected destinations. Keep the app open until it finishes.
   In Music mode, verified copies allow the app to move the corresponding staging
   files into `imported` subfolders. In rekordbox mode, import the exported XML manually.

### Tips for your next sync

Clear the full sync checkbox to update Music or export XML using local tracks alone.
macOS may ask for permission to access your folders or control Music.

- Format and batch size are in **File storage**. Choose AIFF, WAV or ALAC. For
  rekordbox, FLAC is also available. Converted audio is capped at 24-bit / 48 kHz.
- Keep originals and finished tracks in separate folders outside one another. The
  app preserves subfolders when importing a folder, retains originals, skips existing
  outputs and reports filename conflicts. A batch can stop after the current file.
- If the cloud provider cannot retrieve a file, sign in through Finder, check free
  space and retry. If a copy was saved but conversion failed, rescan the originals.
- If the TIDAL account cannot authorize playlist writes, skip the mirror step and
  continue with the local workflow. After a partial update, preview again to check
  what is still missing.

The bundled Tidaler CLI shares settings and login with other Tidaler installs.
Keep the settings directory private. The bundle stores configuration, credentials and
the local index in `~/Library/Application Support/DJ Library Sync/`. Close the app window or
press **Command + Q** to stop the local service. Let any running sync finish first.

</details>

<details>
<summary><strong>Build the Mac app from source (developers)</strong></summary>

For an existing source checkout, run `.venv/bin/python -m dj_sync.setup_gui` from the
repo root after installation. This developer preview opens in the browser and uses
that checkout’s config and .env. Saving reformats config.yaml and removes YAML comments.
The original CLI defaults still apply to older configurations without a `destinations` setting.

To build the app on a Mac with Xcode command-line tools, install the project and PyInstaller
in a local virtual environment and run the build script. It compiles the native AppKit and
WKWebView window and bundles it with the local setup service.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -e '.[desktop]'
sh tools/build-mac.sh
```

The local build and architecture-specific ZIP in `dist/` are ad hoc signed for testing.
Only Developer ID builds include the [Sparkle updater](https://sparkle-project.org/).

### Signed release for sharing

Build on Apple silicon. Use a Python 3.12 or 3.13 distribution whose bundled libraries
also support the minimum macOS release in `tools/build-mac.sh`. The v0.1.5 release
uses a standalone arm64 Python 3.12.16 runtime.

Use a Mac with a Developer ID Application certificate and its private key in Keychain.
The official release also requires the original Sparkle signing key in the login
Keychain under the account `com.vinayr.djlibrarysync`. Keep a secure backup of that
key. Only its public half belongs in `tools/sparkle-public-key.txt`. Never replace it
as part of a routine version bump. Forks must use their own bundle ID, feed URL and
signing key before distributing builds.

Bump the version in `pyproject.toml` and `src/dj_sync/__init__.py` and run the tests.
The build downloads a pinned Sparkle distribution and checks its SHA-256.
Set up a Keychain profile with `xcrun notarytool store-credentials` if needed.
Set `SIGN_IDENTITY` to the certificate's SHA-1 fingerprint and `NOTARY_PROFILE` to
the profile name. Export both variables, then run the following from the checkout.

```sh
sh tools/build-mac.sh
sh tools/notarize-mac.sh
```

The second script submits the signed ZIP in `dist/signed/` to Apple, waits for acceptance,
attaches the ticket to the app and verifies a fresh extraction. It then runs
`sh tools/update-feed.sh` to sign and verify the final ZIP and `appcast.xml`.
If Keychain access was interrupted, rerun that last script without rebuilding.
The submission and review log stay under `build/notary/`.
If the wait times out, pass the submission UUID to `sh tools/notarize-mac.sh` to resume
without rebuilding. Each new build needs a fresh submission.

After committing and pushing the release sources, write the release notes in
`build/notes.md` and run `sh tools/publish-mac.sh build/notes.md`. The script checks
the version, signatures and checksum before publishing the ZIP, SHA-256 and signed
feed together as a stable GitHub release. Keep all three assets on every latest
release. Existing installations use `releases/latest/download/appcast.xml` and
the feed points to the version-specific ZIP. A ZIP-only release breaks update checks.

</details>

---

## Command-line workflow

If you installed the Mac app, you can skip the rest of this README.

Curate your music in Spotify and let the command-line tool keep the rest in step.

- **TIDAL:** every Spotify playlist you map gets an unlisted mirror on TIDAL named `Folder name / Playlist name`.
- **Your files:** tracks you don't already own are downloaded with [Tidaler](https://pypi.org/project/tidaler/) from your own TIDAL subscription, then converted to the format you pick (AIFF by default; WAV, ALAC or FLAC also work; max 24-bit / 48 kHz) with tags and cover art.
- **Music.app:** each mapped playlist is mirrored into one of your configured playlist folders, so rekordbox and your USB sticks pick it up from there.
- **rekordbox directly:** if you don't use Music.app, the same playlists are written to a rekordbox XML that rekordbox imports from its Preferences, one playlist per mapped Spotify playlist, pointing at the files on disk.

It never deletes or rewrites audio you already have, never touches playlists outside the configured Music.app folders, and only ever **adds** to playlists. Every command that changes something is a dry run until you pass an `--apply` flag.

It runs locally on a Mac. Nothing is hosted.

> **Setting this up with an AI coding agent?** Claude Code reads [CLAUDE.md](CLAUDE.md) on its own; other agents should be pointed at [Setup guide for AI agents](#setup-guide-for-ai-agents) below. Both are written for the agent.

---

### What you need for the command line

| Need | Why |
|---|---|
| A Mac with Music.app | The tool drives Music.app through AppleScript. |
| [Homebrew](https://brew.sh) with `python@3.13` and `ffmpeg` | One Python 3.13 runs both this tool and Tidaler; ffmpeg converts FLAC to AIFF. This tool itself accepts any Python 3.11+, but the `python3` that ships with macOS is 3.9 and will not work. |
| **Spotify Premium** on the account that creates the developer app | Since February 2026 Spotify only issues Development Mode apps to Premium accounts. Each person needs their **own** app (free; 5 users per app). |
| **A TIDAL subscription** plus your own TIDAL developer app | Catalog matching, the TIDAL mirrors, and lossless downloads. The developer app must allow user login (Authorization Code flow) with the `playlists.write` scope. |
| Tidaler 0.1.8 | Does the actual downloading, using your TIDAL login. |

Downloading uses your own TIDAL subscription through Tidaler. Make sure that fits TIDAL's terms where you live; that is on you, not on this tool.

### Music.app settings (only if your final playlists live in Music.app)

Skip this section if you build your final playlists in rekordbox and only want the downloads. See "Where do the final playlists live?" in the agent guide.

In Music → Settings → Files, turn on **Keep Music Media folder organized** and **Copy files to Music Media folder when adding to library**. The tool relies on Music.app making its own copy of each import.

Use File → New → Playlist Folder to create a folder for each name in `destinations`. If you have no custom settings, the CLI uses these defaults.

- `Nu DJ Vibes` (receives your playlists mapped as `DJ`)
- `Nu Vibes Vibes` (receives your playlists mapped as `Vibes`)

These are the CLI defaults. The Mac app starts with one folder called `DJ Sets`.
To customize the CLI, set `destinations` in `config.yaml` and use the same folder IDs
under `playlists`. After adding, removing or renaming a folder, check and confirm
your Music folders again.

---

### Command-line quick start

```sh
brew install python@3.13 ffmpeg
git clone <this repo> && cd DJ-Library-Sync
python3.13 -m venv .venv && .venv/bin/python -m pip install -e '.[dev]'
cp .env.example .env && chmod 600 .env          # then fill in your API keys
cp config.example.yaml config.yaml              # then map your playlists
sh tools/setup-tidaler.sh                       # installs the Tidaler CLI and prints the two settings to apply
.venv/bin/dj-sync doctor
```

Then follow the numbered steps in the agent guide below; they're the same steps a person would do. After the first full setup, the only command you need day to day is:

```sh
.venv/bin/dj-sync run --apply-tidal --apply-download --apply-music --archive-imported
```

Before you run it, quit the Tidaler app and open Music.app. If your playlists live in rekordbox rather than Music.app, add `--no-music` and drop `--apply-music --archive-imported`.

---

## Setup guide for AI agents

You are helping a person install DJ Library Sync on their own Mac. Their library is not the one described in `vibe-engineering/`. That folder documents the original author's library (paths, playlists, counts) and is useful for **how** things work, not for what this person has.

### Rules while you work

1. **Never read, print or paste secrets.** Don't `cat` `.env`, token files under `data/`, or `~/.config/tidaler/token.json`. Ask the person to type keys into `.env` themselves. `dj-sync doctor` reports what's missing without showing values.
2. **Dry run first, then a small live step, then the rest.** Every write command defaults to a preview. Use `--limit`, `--only`, `--playlist` and `--max-writes` for the first live runs, read the result back, then widen.
3. **Never delete, move or retag the person's existing audio, and never write to playlists outside the two managed folders.** The tool enforces this; don't work around it.
4. **Don't commit anything under `data/`, `config.yaml` or `.env`.** They're git-ignored on purpose: they hold the person's library, tokens and playlist IDs.
5. **The person chooses a folder for each playlist.** Spotify's API doesn't expose playlist folders, so don't guess from names. Ask them.
6. **Let the person do every browser login themselves.** That covers Spotify consent, TIDAL consent and `tidaler login`. You start the command; they click through.

### Before you start: the briefing

Send the person this, word for word, before running anything. Then wait for their answers. Don't add to it.

> **Quick setup check, 1 minute:**
>
> 1. **Spotify Premium?** Needed to create the developer app. Free won't work.
> 2. **Paid TIDAL?** Downloads come from your own account.
> 3. **Where do you build the playlists you DJ from: Music.app, or rekordbox?**
> 4. **Already have Tidaler installed?** (I'll check too.)
> 5. **Folders:** where is your music now, and where should new tracks go? (Default for new: `~/Music/Tidal-DL`)
>
> I'll save new tracks as **AIFF** and **keep** the original FLAC downloads. Say if you'd rather have WAV, ALAC or FLAC, or want the FLACs deleted after converting (saves space, can't be undone).
>
> **You'll do** two developer-portal signups, three browser logins, one macOS "allow" prompt. About 20 minutes.
> **I'll do** everything in the terminal. Every change is a preview first, nothing is deleted, ever.

If the answer to 1 or 2 is no, stop there and say so in one line. The rest of this section is background for you, not for them.

The full list of what the person must have:

- A Mac with Homebrew.
- **Spotify Premium** on the account that will create the developer app. Free accounts cannot create Development Mode apps any more.
- **A paid TIDAL subscription.** Downloads come from their own account.
- About 20 minutes for two developer portals, three browser logins and one macOS permission prompt. You cannot do any of those for them; you run the commands and they click.

Then ask two questions and write the answers down; they change which steps apply.

**Where do the final playlists live?** "The ones you actually DJ from or export to USB: do you build them in Music.app (iTunes), or directly in rekordbox?"

| Answer | What the tool does for them | Steps |
|---|---|---|
| **Music.app** | Downloads missing tracks as AIFF, imports them, and builds one Music.app playlist per mapped Spotify playlist inside the configured folders. rekordbox then reads the Music.app library. | All steps. They need the configured Music.app folders and settings from "Music.app settings" above. |
| **rekordbox directly** | Downloads missing tracks as tagged AIFFs into `aiff_dir`, then writes a rekordbox XML with one playlist per mapped Spotify playlist, in Spotify order, pointing at the AIFFs and at tracks already on disk. rekordbox imports playlists from that XML (Preferences → Advanced → Database → rekordbox xml). The tool never writes to rekordbox's own database, and rekordbox's XML import adds tracks but does not update ones already in its collection. | Skip the Music.app settings, step 7's `music index`, and step 9; do step 9b instead. Set `music_dirs` to the folder rekordbox already uses so owned tracks aren't downloaded twice. Use `run --no-music --rekordbox-xml` in step 10. |

**Do they already have Tidaler?** Run `.venv/bin/dj-sync doctor` after step 1; its `tidaler.found` block reports a GUI app in `/Applications`, a `tidaler` on PATH, and whether `~/.config/tidaler` already holds settings and a login. If a login is present, they don't need to log in again: the CLI this tool installs shares that config. Its `tidaler.fixes` list holds the exact commands still to run; an empty list means Tidaler is ready.

### Steps

Run commands from the repo root. Each step ends with how to check it worked.

**1. Install.**
```sh
brew install python@3.13 ffmpeg       # skip if present
python3.13 -m venv .venv && .venv/bin/python -m pip install -e '.[dev]'
.venv/bin/pytest -q
```
Check: all tests pass. They're offline and touch no real accounts. If `python3.13` is not found, Homebrew isn't on PATH yet; use `$(brew --prefix)/bin/python3.13`. Don't use bare `python3`: on a Mac that is Apple's 3.9 and pip will refuse the install.

**2. Spotify app.** First confirm their Spotify account is Premium. Then have the person create an app at <https://developer.spotify.com/dashboard>:
- Choose the Web API.
- Add the redirect URI `http://127.0.0.1:8765/callback`. It must be exactly this; `localhost` won't work.
- Paste the Client ID into `SPOTIFY_CLIENT_ID` in `.env`. No client secret is needed.

Then run `.venv/bin/dj-sync auth spotify` and let them approve in the browser within three minutes. They must log in with the same account that owns the app (a Development Mode app serves at most 5 users, and the owner is one).
Check: the command says authentication succeeded.

**3. TIDAL app.** Have them create an app at <https://developer.tidal.com/>:
- Put the Client ID and Client Secret into `TIDAL_CLIENT_ID` and `TIDAL_CLIENT_SECRET`.
- Add the redirect URI `http://127.0.0.1:8766/callback`.
- Enable the scopes `user.read playlists.read playlists.write`.

Then run:
```sh
.venv/bin/dj-sync auth tidal            # catalog access (app credentials)
.venv/bin/dj-sync auth tidal --write    # the person approves playlist writes in the browser
```
Check: both succeed. The second command needs the TIDAL app to allow the user-login (Authorization Code / PKCE) flow. If the portal offers no place to add a redirect URI or the `playlists.write` scope, or the browser login ends in a TIDAL error page (reports mention "error 1002"), stop and tell the person: their app isn't enabled for user login. This tool has no device-code fallback yet. Don't try workarounds with private tokens or cookies. The TIDAL mirrors need this; downloads and Music.app placement do not, so the rest of the setup can continue without step 5.

**4. Map playlists.**

Choose one or more folder names with the person. Use the same folder IDs in
`destinations` and `playlists` in `config.yaml`. For example, with `DJ: Sunset Sessions`
under `destinations`, mapping a playlist called `Golden Hour` to `DJ` places it in
`Sunset Sessions` in Music or rekordbox. Its new TIDAL mirror is called
`Sunset Sessions / Golden Hour`. An existing TIDAL playlist keeps its original name.

1. Run `.venv/bin/dj-sync playlists`. It writes `data/playlist-mapping-worksheet.yaml` listing their Spotify playlists, with the ones this app can read separated from the ones it can't.
2. Ask which playlists to include and which folder each gets. Copy those lines into `config.yaml` under `playlists:`. Keys may be bare 22-character IDs, `spotify:playlist:` URIs or `open.spotify.com/playlist/...` links; the tool normalises them.
3. Set `music_dirs` to where their music already is, from briefing question 5. Music.app people: the Music media folder, usually `~/Music/Music/Media.localized/Music` (check Music → Settings → Files). rekordbox people: every folder rekordbox's collection points at; list each one. The scan is read-only; it exists so tracks they already own aren't downloaded again.

**Ownership matters.** A Development Mode app can only read playlists the person **owns or collaborates on**. Playlists made by Spotify, by a friend, or merely followed return 403. The worksheet marks these "Not readable". If a DJ set lives in one, the person copies it into a playlist of their own first.
Check: `.venv/bin/dj-sync sync --mapped` completes and prints match counts. It is read-only.

**5. TIDAL mirrors.**
```sh
.venv/bin/dj-sync tidal-sync              # preview
.venv/bin/dj-sync tidal-sync --apply      # creates unlisted "Folder name / Playlist name" mirrors and adds the matched tracks
```
Check: a repeat `--apply` makes 0 writes.

**6. Tidaler.**
1. Run `sh tools/setup-tidaler.sh`. It finds Homebrew's Python 3.13 on Apple Silicon or Intel; set `TIDALER_PYTHON` only if it can't.
2. The person runs `.venv-tidaler/bin/tidaler login` themselves. This is not a normal browser login: Tidaler prints a TIDAL URL, the person opens it, approves, lands on a TIDAL page that may look like an error, and pastes that page's full URL back into the terminal. Tell them that in advance.
3. Then set the two Tidaler settings this tool depends on, once:
```sh
.venv-tidaler/bin/tidaler cfg quality_audio HI_RES_LOSSLESS
.venv-tidaler/bin/tidaler cfg format_track "Tracks/{artist_name} - {track_title}{track_explicit} [{track_id}]"
```
Tidaler's default quality is `HIGH`, which is 320 kbps AAC. The converter only accepts FLAC, so without the first line every download fails to convert (`LOSSLESS` also works, at CD quality). The second line puts the TIDAL ID in each filename, which is how the tool identifies what it downloaded.

Two folders receive new music, from briefing question 5. Both default under `~/Music/Tidal-DL`; if the person named another place, use it for both:

| Folder | Set with | Holds |
|---|---|---|
| FLAC originals | `.venv-tidaler/bin/tidaler cfg download_base_path ~/Music/Tidal-DL/FLAC` | What Tidaler downloads. Tidaler's own default is `~/download`, which litters their home folder. |
| AIFFs | `aiff_dir: ~/Music/Tidal-DL/AIFF` in `config.yaml` | What this tool makes for DJing. Music.app people: a staging area, Music.app copies each import into its own library. rekordbox people: the permanent home; point rekordbox's collection at it. |

Set the format and FLAC choice from the briefing's last line in `config.yaml`:

| Format (`output_format`) | Pick it when | Notes |
|---|---|---|
| `aiff` (default) | Unsure, or Music.app | Tags and covers work in Music.app, rekordbox, CDJs. |
| `wav` | Their crew or older gear insists | Tags are less reliably shown by some DJ software. |
| `alac` | They want smaller lossless files in Music.app | `.m4a`. Older CDJs may not play it; check their gear. |
| `flac` | rekordbox only, smallest lossless | Music.app can't import FLAC; `music apply` refuses it. |

`delete_originals: true` removes each FLAC Tidaler downloaded **after** its converted copy has been read back and verified. It never touches FLACs the person put in Tidaler's folder themselves, files in `imported/`, or anything outside Tidaler's tracks folder. Default is `false`: both copies stay, and after Music.app imports the originals move into `imported/` subfolders with `--archive-imported`. Get an explicit yes before setting it to `true`; deleted downloads can only be recovered by downloading again.

4. In `config.yaml`, set `tidaler_bin: .venv-tidaler/bin/tidaler` and `ffmpeg_bin` (`which ffmpeg`).
5. If the person also has the Tidaler GUI app installed, it must be **closed** whenever this tool downloads; they share one login token.

Check: `.venv/bin/dj-sync doctor` shows Tidaler installed, `track_id_in_filenames: true`, `lossless: true`, a session present, and an ffmpeg path. `download --apply` refuses to start if either Tidaler setting is wrong.

**7. What's already on disk.**
```sh
.venv/bin/dj-sync local scan && .venv/bin/dj-sync local match
.venv/bin/dj-sync music index        # Music.app people only; first run triggers macOS's "allow Terminal to control Music" prompt
```
Check: `local match` reports how many mapped tracks are already owned. For Music.app people, `music index` reports each configured folder once; once the person confirms those are the right folders, run `.venv/bin/dj-sync music index --confirm-folders`. rekordbox-only people skip `music index` entirely.

**8. Downloads, ramped.**
```sh
.venv/bin/dj-sync download                       # plan only
.venv/bin/dj-sync download --apply --limit 1     # one track: check the AIFF in the aiff_dir has tags and cover
.venv/bin/dj-sync download --apply --limit 10
.venv/bin/dj-sync download --apply               # up to download_limit (default 50) per run
```
Check: each run reports downloaded = converted, and no failures you can't explain. Tracks TIDAL has withdrawn are marked unavailable and not retried.

After every download or `run`, relay the `tell_the_person` lines from the output, as is. They read like this:
```
41 of 48 songs are ready to play.
3 still in progress, 4 can't be downloaded.
- Nova Hale — Undertow: Not on TIDAL (no matching recording found)
- Artist — Night Drive: On TIDAL's catalog but TIDAL won't serve the file (withdrawn or region-locked)
```
`.venv/bin/dj-sync songs` prints the same summary on demand and writes the full list, with which playlists each song is in, to `data/reports/songs-<time>.md`.

**9. Music.app placement, ramped.** Music.app people only; rekordbox-only people skip to step 10.
```sh
.venv/bin/dj-sync music report                                          # zero writes
.venv/bin/dj-sync music apply --apply --playlist <one Spotify ID> --max-writes 1
.venv/bin/dj-sync music apply --apply --archive-imported
```
Check: in Music.app the playlist exists inside the right folder with its tracks and covers, and a repeat `apply` makes 0 writes.

**9b. rekordbox playlists (rekordbox people; Music.app people may use it too).**
```sh
.venv/bin/dj-sync rekordbox export        # writes data/rekordbox/rekordbox.xml; no network, nothing else written
```
The output lists how many tracks were placed, how many are still missing per playlist (not downloaded yet, or no TIDAL match), and the exact clicks in rekordbox: Preferences → Advanced → Database → rekordbox xml → Imported Library, choose the file; then in the browser tree expand "rekordbox xml", right-click a playlist, "Import Playlist". The person does the rekordbox clicks. To keep the file somewhere rekordbox already watches, set `rekordbox_xml` in `config.yaml`.
Check: in rekordbox the playlist appears under its assigned folder in the rekordbox xml node with the expected count, and importing it shows the tracks with artwork. A repeat export produces an identical file.

**10. Steady state.** From now on, after editing playlists in Spotify, run one of:
```sh
.venv/bin/dj-sync run --apply-tidal --apply-download --apply-music --archive-imported   # Music.app
.venv/bin/dj-sync run --no-music --rekordbox-xml --apply-tidal --apply-download        # rekordbox only
```
After a rekordbox run, re-import the changed playlists from the rekordbox xml node; rekordbox doesn't do that on its own.
Without `--no-music`, `run` stops before downloading if Music.app's folders were never confirmed, because the Music.app index runs first. Re-run it if more than 50 tracks were missing. A new Spotify playlist needs a folder assignment in `config.yaml` first.

### When something goes wrong

| Symptom | Fix |
|---|---|
| Spotify dashboard won't create an app, or says Premium is required | The account isn't Spotify Premium. Development Mode apps need one since February 2026. |
| TIDAL browser login ends on an error page; "error 1002" | The TIDAL developer app isn't enabled for user login (Authorization Code flow). Check the portal for redirect URI and scopes; if there's no such option, the person asks TIDAL. Skip step 5 until then. |
| "Tidaler's quality_audio is 'HIGH'" / `lossless: false` in doctor | `.venv-tidaler/bin/tidaler cfg quality_audio HI_RES_LOSSLESS` |
| "Tidaler's format_track must contain {track_id}" | Run the `cfg format_track` line from step 6. |
| "Invalid config: …" | The message names the key or playlist. Playlist keys may be IDs, URIs or open.spotify.com links; values must match an ID in `destinations` (default `DJ` or `Vibes`). |
| "Tidaler's GUI app is running" | Quit the Tidaler app, then re-run. |
| "macOS blocked Automation access to Music" | System Settings → Privacy & Security → Automation: allow the terminal app to control Music. |
| "Music.app is not running" | Open Music.app, or use `run --no-music` if their playlists live in rekordbox. |
| `run` stops at `music_index` with "Run `dj-sync music index --confirm-folders`" | Music.app people: do step 7. rekordbox-only people: add `--no-music`. |
| Tidaler asks to log in, or the run says to run `tidaler login` | The person runs `.venv-tidaler/bin/tidaler login`. |
| "Expected exactly one folder playlist named …" | Create (or de-duplicate) each folder using the configured name. |
| "Music.app reported … playlist(s) outside the managed folders …" | Music.app returned an incomplete playlist list. Wait a minute and retry. If it persists, a linked playlist was moved out of its folder. |
| Spotify 403 on a playlist | The person doesn't own or collaborate on it. Copy it into a playlist they own. |
| Tracks stay in review / no TIDAL match | See "Review page" below. |
| A cover is missing in Music.app | `.venv/bin/dj-sync music artwork --apply` |
| rekordbox shows a playlist but a track is greyed out or missing | The file moved after the export. Re-run `rekordbox export` and re-import the playlist. The export lists only files that existed at export time. |
| "Music.app can't import FLAC" | `output_format: flac` only works for rekordbox people. Switch to `aiff`, `wav` or `alac`, or use `run --no-music --rekordbox-xml`. |
| `rekordbox export` says `skipped` for a playlist | It was never synced. Run `.venv/bin/dj-sync sync --mapped` first. |

---

## Optional extras

**Review page (unmatched tracks).** Tracks the matcher can't place confidently go to review rather than being guessed.
1. `.venv/bin/dj-sync review export`
2. `.venv/bin/python tools/review-page/build.py data/reports/sync-<latest>.json`
3. Publish `data/review/tidal-match-review.html` as a Claude artifact. There it saves choices as you go and offers a "Download decisions" button. Opened as a plain local file it shows everything, but it can't save, so write the decisions file by hand instead:
   `{"decisions": [{"spotify_id": "…", "decision": "match", "tidal_id": "123"}]}`. The other decisions are `no_match`, `local` and `skip`.
4. `.venv/bin/dj-sync review import <decisions.json>`

**Energy ratings.** This gives each track a 1–5 star rating in Music.app (1 Chill … 5 Peak), relative to its playlist. Rekordbox and CDJs can sort by it.
1. `.venv/bin/dj-sync energy analyse` analyses the audio with ffmpeg; about 15 minutes for 2,000 tracks.
2. `energy export`, then `.venv/bin/python tools/energy-page/build.py`, then check and correct on `data/energy/energy-ratings.html`. Like the review page, it saves only when published as a Claude artifact. The hand-written format is `{"ratings": [{"music_id": "…", "stars": 4, "home": null}]}`.
3. `energy import <ratings.json>`, then `energy apply --apply`.

Stars the person set themselves are never replaced by a guess.

**Cover repair.** `.venv/bin/dj-sync music artwork --apply` makes covers show for tracks the tool imported.

## Commands

| Command | Writes to | What it does |
|---|---|---|
| `doctor` | nothing | Settings check; no network, no secrets printed |
| `auth spotify` / `auth tidal [--write]` | `data/` tokens | Browser logins |
| `playlists` | `data/` | Lists Spotify playlists and writes a mapping worksheet |
| `sync --mapped` | `data/` ledger | Reads mapped playlists and matches them on TIDAL (read-only) |
| `tidal-sync [--apply]` | TIDAL | Creates and fills the unlisted mirrors |
| `local scan` / `local match` | `data/` ledger | Finds which tracks are already on disk (read-only) |
| `download [--apply]` | Tidaler folder, output folder | Downloads missing tracks, verifies by tags, converts to `output_format`; deletes originals only if `delete_originals: true` |
| `songs` | one report file | Ready / in progress / can't download, per song, with the reason |
| `music index [--confirm-folders]` / `music report` | `data/` ledger | Reads Music.app (read-only) |
| `music apply [--apply]` | Music.app | Creates playlists in the configured folders, adds and imports tracks |
| `music artwork [--apply]` | covers of the tool's imports | Repairs missing covers |
| `run [--apply-…] [--no-music] [--rekordbox-xml]` | as flagged | Whole pipeline; each write surface has its own flag; `--no-music` skips the three Music.app stages; `--rekordbox-xml` writes the XML last |
| `rekordbox export [--out]` | one XML file (`rekordbox_xml`) | Every mapped playlist as a rekordbox XML tree pointing at files on disk |
| `review export` / `review import` | `data/` ledger | Decisions for unmatched tracks |
| `energy analyse/export/import/apply` | Music.app star ratings (apply only) | Energy ratings |

Developer checks: `.venv/bin/pytest -q`, `.venv/bin/ruff check src tests`, `.venv/bin/ruff format --check src tests`, `.venv/bin/mypy src`.

## How it's built

- **[vibe-engineering/](vibe-engineering/README.md):** architecture, the safety invariants and how they're enforced, every design decision with its reasoning, and a log per work session.
- **[docs/](docs/):** the earlier research (API limits, Tidaler review) and the original proof-of-concept record.
- **[SPEC.md](SPEC.md):** the original specification.
