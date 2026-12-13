#!/usr/bin/env bash
# Mac mini side of the setup. Called by scripts/setup_mac.ps1 from the laptop over SSH;
# can also be run by hand on the Mac from the repo root. Safe to run again.
set -euo pipefail
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$(dirname "$0")/.."

HANDOFF="${VLD_HANDOFF:-$HOME/handoff}"
PROJ="$HANDOFF/projects/vacuum-leak-detective"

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

# Syncthing does not sync .stignore itself, so each machine needs its own copy.
if [ -d "$HANDOFF" ] && [ ! -f "$HANDOFF/.stignore" ]; then
  cp handoff-template/.stignore "$HANDOFF/.stignore"
  echo "Installed $HANDOFF/.stignore"
fi

uv run vld info
