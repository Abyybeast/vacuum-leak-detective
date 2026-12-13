<#
Start a job on the Mac mini from the laptop, or follow its log.

Examples:
  .\scripts\mac_job.ps1 -Name smoke -Command "uv run vld info"
  .\scripts\mac_job.ps1 -Name bench-mac -Command "uv run vld generate --n 1000 --workers auto --seed 1 --out `$VLD_DATA_DIR/bench-mac"
  .\scripts\mac_job.ps1 -Name bench-mac -Logs

Write `$VLD_... (with a backtick) so PowerShell passes the variable to the Mac unexpanded.
Commit first: the Mac runs the last commit, not uncommitted edits.
Results and status appear in the synced handoff folder under results/jobs/.
#>
param(
    [Parameter(Mandatory = $true)][string]$Name,
    [string]$Command,
    [switch]$Logs,
    # SSH alias from ~/.ssh/config (Tailscale address, works on and off the home LAN).
    [string]$MacHost = "macmini",
    [string]$RepoPath = "Projects/vacuum-leak-detective"
)

$ErrorActionPreference = "Stop"

if ($Name -notmatch '^[A-Za-z0-9_-]+$') {
    throw "Name may only contain letters, digits, '-' and '_'."
}

if ($Logs) {
    # Show the newest log for this job name; Ctrl+C to stop following.
    ssh -t $MacHost "cd ~/$RepoPath && set -a && source .env && set +a && d=`$(ls -dt `$VLD_RESULTS_DIR/jobs/*-$Name 2>/dev/null | head -n1) && cat `$d/status.txt && tail -n 40 -f `$d/log.txt"
    exit $LASTEXITCODE
}

if (-not $Command) { throw "Give -Command, or use -Logs to follow a running job." }

if (git status --porcelain --untracked-files=no) {
    Write-Warning "You have uncommitted changes. The Mac runs the last commit only."
}

# Push the current commit straight into the Mac's checkout (remote 'mac', updateInstead).
$branch = git rev-parse --abbrev-ref HEAD
git push --quiet mac "${branch}:main"
if ($LASTEXITCODE -ne 0) { throw "git push to the Mac failed. Run scripts\setup_mac.ps1 once." }
# Also back up to GitHub when an 'origin' remote exists (not required by the Mac).
if (git remote | Select-String -Quiet '^origin$') { git push --quiet origin $branch }

$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Command))
ssh $MacHost "bash ~/$RepoPath/scripts/run_job.sh $Name $b64"
