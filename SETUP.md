# Setup — laptop (Windows) + Mac mini

Code travels from the laptop to the Mac with **git over SSH** (no GitHub login needed on the Mac; GitHub is an optional backup). Data and results travel through the **Syncthing** folder `handoff`. Each machine has its own `.venv` and `.env`; neither is ever synced.

```
Laptop                                       Mac mini (always on)
D:\github\vacuum-leak-detective  --git push-->  ~/Projects/vacuum-leak-detective   (remote "mac")
D:\handoff\projects\vacuum-leak-detective  <-Syncthing->  ~/handoff/projects/vacuum-leak-detective
          data/   results/   results/jobs/
```

The Mac is reached with the SSH alias `macmini` from `~/.ssh/config` (Tailscale address, user `afifcahyakautsar`), so it works at home and away.

## 1. Laptop
```
cd D:\github\vacuum-leak-detective
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
```
Installs `uv` if needed, builds `.venv` from `uv.lock` with Python 3.12, creates `.env`, the data/results folders and `D:\handoff\.stignore`, then prints `vld info`.

### CAD and render tools (laptop, for Phase 4b-4d)
Installed on 2026-12-13: FreeCAD 1.0 (per-user, `%LOCALAPPDATA%\Programs\FreeCAD 1.0\bin`), Blender 5.3, ffmpeg, NVIDIA RTX 3050 Laptop GPU (4 GB). Paths are in `.env` (`VLD_FREECADCMD`, `VLD_FREECAD_GUI`, `VLD_BLENDER`, `VLD_CYCLES_DEVICE=OPTIX`; use `CUDA` if Blender does not offer OptiX). For a fresh laptop: `winget install FreeCAD.FreeCAD`, `winget install BlenderFoundation.Blender`, `winget install Gyan.FFmpeg`. CAD test dependencies: `uv sync --group cad`. Keep the laptop plugged in during long renders.

## 2. Mac mini (once, from the laptop)
Needs a first commit in the laptop repo and `ssh macmini echo ok` working without a password.
```
powershell -ExecutionPolicy Bypass -File .\scripts\setup_mac.ps1
```
Creates `~/Projects/vacuum-leak-detective` on the Mac, adds the git remote `mac`, pushes the code, then runs `scripts/setup_mac.sh` there: `.venv`, `.env` (`VLD_MACHINE=macmini`, Blender/FreeCAD paths, `VLD_CYCLES_DEVICE=METAL`), data/results folders, `~/handoff/.stignore`, and `vld info`. Safe to run again.

FreeCAD, Blender and ffmpeg are **not** installed on the Mac by default (about 2 GB). Install them only when the Mac joins the render work (Phase 4d):
```
ssh macmini "bash ~/Projects/vacuum-leak-detective/scripts/setup_mac.sh --tools"
```

## 3. First cross-machine test
```
.\scripts\mac_job.ps1 -Name smoke -Command "uv run vld info"
```
Within seconds `D:\handoff\projects\vacuum-leak-detective\results\jobs\<stamp>-smoke\` appears on the laptop with `status.txt` = `done ...` and `log.txt` showing `machine : macmini`.

## Daily workflow
1. Code on the laptop with Claude Code; commit.
2. Heavy runs: `.\scripts\mac_job.ps1 -Name <job> -Command "<command>"`. It pushes the commit to the Mac, then starts the job in the background (`nohup` + `caffeinate`, no tmux).
3. Follow: `.\scripts\mac_job.ps1 -Name <job> -Logs`, or watch `results\jobs\` in the synced folder.
4. Record durations in the `## Benchmarks` table of `D:\handoff\machines.md`.

## Keeping RAM and disk use low
- **Workers:** `--workers auto` = CPU count − 1, capped so workers use at most (RAM − 4 GB) at ~400 MB each (`src/vld/resources.py`). `vld info` shows the number for each machine.
- **Environments:** one `.venv` per machine (~0.4 GB). On the Mac, uv clones files from its cache (APFS), so the venv costs almost nothing extra. On the laptop the uv cache is on C: and the project on D:, so uv copies the files instead (~0.4 GB).
- **Sync:** `.stignore` keeps `.venv`, `.git`, caches and `.env` out of Syncthing. Only `data/` and `results/` are synced.
- **Cleanup when space is short:** `uv cache prune` on either machine removes cache entries no project uses. Delete old `data/run-*` folders you no longer need; they are re-creatable from `(seed, n)`.
