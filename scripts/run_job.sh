#!/usr/bin/env bash
# Runs on the Mac mini. Called by scripts/mac_job.ps1 from the laptop over SSH.
# Usage: run_job.sh <name> <base64-encoded command>
# The laptop has already pushed the code into this checkout (git updateInstead), so no
# pull is needed. Syncs the environment, then runs the command in the background with
# nohup + caffeinate (no tmux needed; the Mac stays awake until the job ends).
# Status and log go to $VLD_RESULTS_DIR/jobs/<stamp>-<name>/ (synced folder).
set -euo pipefail

NAME="$1"
CMD="$(printf '%s' "$2" | base64 --decode)"

# Non-interactive SSH shells do not load ~/.zshrc, so set PATH explicitly.
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

REPO="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO"

if [ ! -f .env ]; then
  echo "Missing .env in $REPO. Run scripts/setup_mac.ps1 from the laptop first." >&2
  exit 1
fi
set -a; source .env; set +a

PIDDIR="$HOME/.cache/vld-jobs"
mkdir -p "$PIDDIR"
PIDFILE="$PIDDIR/$NAME.pid"
if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
  echo "A job named '$NAME' is already running (pid $(cat "$PIDFILE")). Pick another name or wait." >&2
  exit 1
fi

# --locked: fail instead of silently changing uv.lock; fast no-op when nothing changed.
uv sync --locked --quiet

STAMP="$(date '+%Y%m%d-%H%M%S')"
JOBDIR="$VLD_RESULTS_DIR/jobs/$STAMP-$NAME"
mkdir -p "$JOBDIR"
printf '%s\n' "$CMD" > "$JOBDIR/command.txt"
git rev-parse --short HEAD > "$JOBDIR/commit.txt"
echo "queued $(date '+%Y-%m-%dT%H:%M:%S')" > "$JOBDIR/status.txt"

# Write the runner as a file so the command needs no extra quoting.
cat > "$JOBDIR/run.sh" <<EOF
#!/usr/bin/env bash
export PATH="$PATH"
cd "$REPO"
set -a; source .env; set +a
echo "running \$(date '+%Y-%m-%dT%H:%M:%S') machine=\$VLD_MACHINE" > "$JOBDIR/status.txt"
start=\$(date +%s)
if ( $CMD ) > "$JOBDIR/log.txt" 2>&1; then s=done; else s=failed; fi
echo "\$s \$(date '+%Y-%m-%dT%H:%M:%S') duration_s=\$(( \$(date +%s) - start ))" > "$JOBDIR/status.txt"
rm -f "$PIDFILE"
EOF
chmod +x "$JOBDIR/run.sh"

# caffeinate -i: block idle sleep only while the job runs. nohup: survive SSH logout.
nohup caffeinate -i "$JOBDIR/run.sh" > /dev/null 2>&1 &
echo $! > "$PIDFILE"
echo "Started job '$NAME' on $(hostname) (pid $!)"
echo "Status: $JOBDIR/status.txt"
