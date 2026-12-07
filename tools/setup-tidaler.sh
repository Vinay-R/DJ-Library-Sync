#!/bin/sh
# Install the Tidaler command-line tool into its own virtual environment.
#
# Tidaler 0.1.8 requires Python 3.12 or 3.13, so it gets a venv of its own regardless of
# which Python runs dj-sync. Nothing here touches Tidaler's own config or token; the CLI
# shares ~/.config/tidaler with the GUI app, so an existing login carries over.
#
# Python is found in this order: $TIDALER_PYTHON, Homebrew on Apple Silicon, Homebrew on
# Intel, then python3.13 / python3.12 on PATH.
set -eu
cd "$(dirname "$0")/.."
VERSION="${TIDALER_VERSION:-0.1.8}"
PY="${TIDALER_PYTHON:-}"
if [ -z "$PY" ]; then
  for candidate in /opt/homebrew/bin/python3.13 /usr/local/bin/python3.13 \
      /opt/homebrew/bin/python3.12 /usr/local/bin/python3.12; do
    if [ -x "$candidate" ]; then PY="$candidate"; break; fi
  done
fi
if [ -z "$PY" ]; then
  PY="$(command -v python3.13 || command -v python3.12 || true)"
fi
if [ -z "$PY" ] || [ ! -x "$PY" ]; then
  echo "Python 3.12 or 3.13 not found. Install it (brew install python@3.13) or set TIDALER_PYTHON." >&2
  exit 2
fi
echo "Using $PY"
"$PY" -m venv .venv-tidaler
.venv-tidaler/bin/python -m pip install --quiet --upgrade pip
.venv-tidaler/bin/python -m pip install --quiet "tidaler==$VERSION"
printf 'tidaler installed: '
.venv-tidaler/bin/tidaler --version
echo "Binary: $(pwd)/.venv-tidaler/bin/tidaler"
echo
echo "Next, the person runs:  .venv-tidaler/bin/tidaler login"
echo "Then set the three settings this tool depends on (see README step 6):"
echo "  .venv-tidaler/bin/tidaler cfg download_base_path ~/Music/Tidal-DL/FLAC   # or the person's chosen folder"
echo "  .venv-tidaler/bin/tidaler cfg quality_audio HI_RES_LOSSLESS"
echo "  .venv-tidaler/bin/tidaler cfg format_track \"Tracks/{artist_name} - {track_title}{track_explicit} [{track_id}]\""
