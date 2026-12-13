<#
One-time Mac mini setup, run from the LAPTOP (repo root, after the first commit):
  powershell -ExecutionPolicy Bypass -File .\scripts\setup_mac.ps1

What it does (safe to run again):
  1. Creates the code folder on the Mac as an empty git repo that accepts pushes into its
     checked-out branch (receive.denyCurrentBranch=updateInstead). The Mac needs no GitHub
     login: the laptop pushes code to it over SSH.
  2. Adds the git remote 'mac' on the laptop and pushes the current commit.
  3. Runs scripts/setup_mac.sh on the Mac (uv environment, .env, data folders, .stignore).
#>
param(
    [string]$MacHost = "macmini",
    [string]$RepoPath = "Projects/vacuum-leak-detective"
)
$ErrorActionPreference = "Stop"

ssh $MacHost "mkdir -p ~/$RepoPath && cd ~/$RepoPath && (test -d .git || git init -q -b main) && git config receive.denyCurrentBranch updateInstead && echo 'Mac repo ready: '`$(pwd)"
if ($LASTEXITCODE -ne 0) { throw "SSH to '$MacHost' failed. Check: ssh $MacHost echo ok" }

$url = "${MacHost}:$RepoPath"
if (git remote | Select-String -Quiet '^mac$') { git remote set-url mac $url } else { git remote add mac $url }

$branch = git rev-parse --abbrev-ref HEAD
git push mac "${branch}:main"
if ($LASTEXITCODE -ne 0) { throw "git push to the Mac failed." }

ssh $MacHost "bash ~/$RepoPath/scripts/setup_mac.sh"
