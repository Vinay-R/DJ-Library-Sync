#!/bin/sh
# Package the pinned upstream CLI as a separate executable, using its installed entry point.
set -eu
cd "$(dirname "$0")/.."
export PYINSTALLER_CONFIG_DIR="$PWD/build/pyinstaller-cache"
mkdir -p build/audio-tools build/notices
.venv/bin/python - <<'PYTHON'
from importlib.metadata import distribution
from pathlib import Path
import shutil
dist=distribution("tidaler")
assert dist.version == "0.1.8"
entry, = (e for e in dist.entry_points if e.name=="tidaler" and e.group=="console_scripts")
assert entry.value=="tidaler.cli:app"
Path("build/cli_entry.py").write_text("from tidaler.cli import app\napp()\n")
license, = (f for f in dist.files if str(f).endswith("licenses/LICENSE"))
shutil.copyfile(dist.locate_file(license), "build/notices/Tidaler-license.txt")
PYTHON
set --
if [ -n "${SIGN_IDENTITY:-}" ]; then
    set -- --codesign-identity "$SIGN_IDENTITY"
fi
.venv/bin/pyinstaller "$@" --noconfirm --onefile --console --name tidaler \
  --copy-metadata tidaler --copy-metadata tidalapi --collect-submodules tidalapi \
  --collect-submodules tidaler.model --distpath build/audio-tools --specpath build \
  build/cli_entry.py
