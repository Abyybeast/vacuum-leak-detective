# Fresh-clone check: clone the repo into a temporary folder and run what the README and the
# explainer video show (uv sync, vld generate, vld diagnose, pytest). Each command's output is
# saved to video/build/terminal/ in THIS checkout, so the video can show it verbatim.
# Usage:  powershell -ExecutionPolicy Bypass -File scripts\fresh_clone_check.ps1 -Source <path-or-url>
param(
    [Parameter(Mandatory = $true)][string]$Source,
    [switch]$SkipTests
)
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$tmp = Join-Path $env:TEMP "vld-fresh-$stamp"
$logs = Join-Path $repo "video\build\terminal"
New-Item -ItemType Directory -Force $logs | Out-Null

git clone --quiet $Source $tmp
if ($LASTEXITCODE -ne 0) { throw "git clone failed" }
Set-Location $tmp
# A fresh clone has no .env: point data and results inside the clone.
$env:VLD_DATA_DIR = Join-Path $tmp "data"
$env:VLD_RESULTS_DIR = Join-Path $tmp "results"

$steps = @(
    @{ name = "uv-sync"; cmd = "uv sync" },
    @{ name = "vld-generate"; cmd = "uv run vld generate --n 1000 --workers auto --out data/run-1" },
    @{ name = "vld-diagnose"; cmd = "uv run vld diagnose --data data/run-1 --out results/run-1" }
)
if (-not $SkipTests) { $steps += @{ name = "pytest"; cmd = "uv run pytest -q" } }

$i = 0
foreach ($s in $steps) {
    $i++
    $log = Join-Path $logs ("{0}-{1}.txt" -f $i, $s.name)
    Write-Host "[$i/$($steps.Count)] $($s.cmd)"
    $t0 = Get-Date
    # cmd /c keeps native stderr out of PowerShell's error stream; output goes to the log.
    $out = cmd /c "$($s.cmd) 2>&1"
    $code = $LASTEXITCODE
    $out | ForEach-Object { Write-Host $_ }
    # UTF-8 without BOM (Tee-Object in Windows PowerShell 5.1 would write UTF-16).
    [System.IO.File]::WriteAllLines($log, [string[]]$out, (New-Object System.Text.UTF8Encoding $false))
    $sec = [math]::Round(((Get-Date) - $t0).TotalSeconds, 1)
    if ($code -ne 0) { Write-Host "FAILED ($code) after $sec s: $($s.cmd)"; exit $code }
    Write-Host "ok ($sec s)"
}
Write-Host "Fresh clone OK: $tmp"
Write-Host "Logs: $logs"
