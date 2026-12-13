# Laptop (Windows) setup. Run from the repo root in PowerShell (safe to run again):
#   powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
$ErrorActionPreference = "Stop"

function Have($cmd) { [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }

if (-not (Have git)) { throw "Git is not installed. Install Git for Windows first." }

if (-not (Have uv)) {
    Write-Host "Installing uv..."
    winget install --id=astral-sh.uv -e --accept-source-agreements --accept-package-agreements
    Write-Host "uv installed. Close and reopen PowerShell, then run this script again."
    exit 0
}

# Python 3.12 from .python-version (reuses an installed 3.12); --locked keeps uv.lock as is.
uv sync --locked

if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
    Write-Host "Created .env from .env.example. Check the paths inside."
}

$handoff = "D:\handoff"
$dirs = @("$handoff\projects\vacuum-leak-detective\data", "$handoff\projects\vacuum-leak-detective\results\jobs")
foreach ($d in $dirs) { New-Item -ItemType Directory -Force -Path $d | Out-Null }

# Syncthing does not sync .stignore itself, so each machine needs its own copy.
if ((Test-Path $handoff) -and -not (Test-Path "$handoff\.stignore")) {
    Copy-Item handoff-template\.stignore "$handoff\.stignore"
    Write-Host "Installed $handoff\.stignore"
}

uv run vld info

Write-Host ""
Write-Host "Done. Next, once: commit, then set up the Mac from here:"
Write-Host "  powershell -ExecutionPolicy Bypass -File .\scripts\setup_mac.ps1"
