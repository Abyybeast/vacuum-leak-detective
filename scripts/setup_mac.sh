#!/usr/bin/env bash
# Mac mini side of the setup. Called by scripts/setup_mac.ps1 from the laptop over SSH;
# can also be run by hand on the Mac from the repo root. Safe to run again.
#   --tools  also install ffmpeg, FreeCAD and Blender with Homebrew (about 2 GB; only needed
#            for Phase 4b-4d rendering and CAD on the Mac).
set -euo pipefail
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$(dirname "$0")/.."

HANDOFF="${VLD_HANDOFF:-$HOME/handoff}"
PROJ="$HANDOFF/projects/vacuum-leak-detective"

if [ "${1:-}" = "--tools" ]; then
  brew install ffmpeg
  brew install --cask freecad || echo "FreeCAD cask failed; install it from freecad.org" >&2
  brew install --cask blender || echo "Blender cask failed; install it from blender.org" >&2
fi

if ! command -v uv >/dev/null; then
  if command -v brew >/dev/null; then brew install uv; else
    echo "uv not found and Homebrew missing. Install uv: https://docs.astral.sh/uv/" >&2
    exit 1
  fi
fi

# Python 3.12 from .python-version; reuses an existing 3.12 (Homebrew or uv) if present.
# uv clones files from its cache on APFS, so the .venv costs almost no extra disk.
uv sync --locked --quiet

if [ ! -f .env ]; then
  cat > .env <<EOF
VLD_MACHINE=macmini
VLD_DATA_DIR=$PROJ/data
VLD_RESULTS_DIR=$PROJ/results
EOF
  echo "Created .env (VLD_MACHINE=macmini, paths under $PROJ)."
fi
mkdir -p "$PROJ/data" "$PROJ/results/jobs"

# Tool paths for CAD and rendering (added once; edit .env if the apps live elsewhere).
add_env() { grep -q "^$1=" .env || echo "$1=$2" >> .env; }
add_env VLD_BLENDER /Applications/Blender.app/Contents/MacOS/Blender
add_env VLD_CYCLES_DEVICE METAL
add_env VLD_FREECADCMD /Applications/FreeCAD.app/Contents/Resources/bin/FreeCADCmd

# Syncthing does not sync .stignore itself, so each machine needs its own copy.
if [ -d "$HANDOFF" ] && [ ! -f "$HANDOFF/.stignore" ]; then
  cp handoff-template/.stignore "$HANDOFF/.stignore"
  echo "Installed $HANDOFF/.stignore"
fi

uv run vld info
