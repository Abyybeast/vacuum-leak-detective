# Machine plan — which task runs where

Machines: **Laptop** = HP Victus, Windows, NVIDIA GeForce RTX 3050 Laptop GPU (4 GB, driver 610.91), 12 threads, 15.3 GB RAM, used interactively, may sleep or leave. **Mac mini** = M6, macOS, 12 cores, 16 GB unified memory, always on, headless (RustDesk + SSH alias `macmini`, jobs via `scripts/mac_job.ps1` with nohup + caffeinate). Rules come from the dual-machine-router skill: hard constraints first, then interactive work, then availability (> 30 min → Mac), then measured speed, then storage.

## Allocation

| # | Task | Machine | Reason |
|---|------|---------|--------|
| 1 | Coding with Claude Code, git, tests | Laptop | interactive |
| 2 | Physics core, plots, MATLAB-style figures | Laptop | interactive, quick |
| 3 | Generate 10,000 fault scenarios (`vld generate`) | **Mac** | CPU-bound batch, long, survives laptop sleep; confirm with the 1,000-scenario benchmark |
| 4 | Train and evaluate diagnosis model (`vld diagnose`) | **Mac** | batch; features are small, results to synced folder |
| 5 | FreeCAD model build, STEP/STL export (`vld cad`) | Laptop (Mac also works) | takes about a minute; you inspect the result in the FreeCAD GUI |
| 6 | Technical drawing PDF (`vld drawing`) | **Laptop only** | TechDraw export needs the FreeCAD GUI; you check dimensions by eye |
| 7 | Blender scene setup, materials, lighting, test stills | Laptop | interactive look development, fast GPU feedback |
| 8 | Blender final frames: turntable and exploded view | **Both, split by measured speed** | frame ranges are independent; see protocol below |
| 9 | Video encode with ffmpeg | **Mac** | CPU job; runs after all frames have synced |
| 10 | Interactive web demo, README, one-pager | Laptop | interactive |
| 11 | Benchmark log in `handoff/machines.md` | Both | one row per timed job |

If the laptop is closed or away, tasks 3, 4, 8 (Mac share) and 9 keep running on the Mac; everything else waits.

## Storage
- Code: git. Data and results: synced `handoff/projects/vacuum-leak-detective/{data,results}`.
- Frames: `results/renders/<mode>/frame_0001.png`, one file per frame, one writer per file.
- On the Mac, the handoff folder is `~/handoff` on the internal disk (228 GB, 131 GB free on 2026-12-13; no external SSD attached). If an external SSD is added later, move the handoff folder there. Check free space before a render: stop if under 15 GB on the target.

## Split-render protocol (laptop + Mac in parallel)
1. **Time one frame on each machine** with identical settings (same samples, resolution, denoiser):
   - Laptop: `uv run vld render --mode turntable --frames 1-1 --log-benchmark` (device OPTIX; also try CUDA once and keep the faster).
   - Mac: `.\scripts\mac_job.ps1 -Name rt1 -Command "uv run vld render --mode turntable --frames 1-1 --log-benchmark"` (device METAL).
   - The first GPU render includes kernel compile time; render two frames and use the second frame's time.
2. **Compute the split.** Let `t_L` and `t_M` be seconds per frame. Laptop share = `N · (1/t_L) / (1/t_L + 1/t_M)` frames, Mac gets the rest. Example form: frames 1–k on the laptop, k+1–N on the Mac.
3. **Run three timed experiments** on the same frame set (use 60 frames if the full 120 would take too long):
   - A: laptop alone, B: Mac alone, C: both in parallel with the split from step 2.
   - Record wall-clock time of each. Speed-up of the combination = `min(A, B) / C`.
4. **Check before encoding:** Syncthing "Up to Date" on both machines, no `*.sync-conflict-*` files, frame count equals N.
5. **Encode on the Mac:** `ffmpeg -framerate 30 -i frame_%04d.png -c:v libx264 -crf 20 -preset veryfast -pix_fmt yuv420p turntable.mp4`.
6. Write the three durations and the speed-up into `handoff/machines.md`. Use these numbers for the next decision instead of guesses.

## What the dual-machine experiment answers
- Which machine is faster per task type (scenario generation, ML training, Blender frames, ffmpeg)?
- Does parallel rendering on both machines beat the better single machine, and by how much?
- How much time does synchronisation and handoff cost (time between "frame written" and "frame visible on the other machine")?
- Is the laptop still comfortable to use while it renders (fan noise, temperature, lag)?

## Safety
- Never start the same long job on both machines; one machine per job name.
- Do not edit a file in the synced folder on one machine while a job on the other machine writes into it.
- Secrets (`.env`, tokens) are never placed in the synced folder.
