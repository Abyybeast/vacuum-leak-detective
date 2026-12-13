# Prompts for Claude Code — paste one phase at a time

Which machine runs which step: see `MACHINE_PLAN.md`.

Open Claude Code in the repo folder (`D:\github\vacuum-leak-detective`). Claude Code reads `CLAUDE.md` automatically. Paste one phase, let it finish, check the acceptance list yourself, commit, then move on. Do not paste several phases at once.

---

## Phase 0 — Scaffold and environment check

```
Read CLAUDE.md and SETUP.md. Create the package skeleton from the repository layout in CLAUDE.md (empty modules with docstrings), a `vld` CLI entry point with a `vld info` command that prints Python version, platform, CPU count, VLD_MACHINE and the resolved data/results paths from .env, and one smoke test. Do not write physics yet.
Then run `uv run pytest -q` and `uv run vld info` and show me the output.
```

Acceptance:
- [ ] `uv run vld info` prints the right machine name and paths on the laptop
- [ ] Same command works on the Mac after `git pull && uv sync` (run `scripts/mac_job.ps1 -Command "uv run vld info"`)

---

## Phase 1 — Physics core with sanity tests

```
Implement units.py, physics.py and simulate.py following the physics model in CLAUDE.md.
Write the tests FIRST, then the code. Required tests:
1. Constant-speed pump-down with no gas load matches P(t) = P0·exp(−S·t/V) within 1 %.
2. Steady state with a constant gas load Q matches P = P_ult + Q/S_eff within 1 %.
3. Rate-of-rise with only a real leak is linear with slope Q_leak/V within 1 %.
4. Rate-of-rise with only a virtual leak levels off at the trapped-volume equilibrium pressure.
5. Conductance: S_eff is always ≤ min(S_p, C).
6. Pa/Torr round-trip is exact to 1e-12.
Cite the source of every formula in a comment. List any coefficient you could not verify.
Finish with one MATLAB-style figure (plotting.py) of a normal pump-down from 1 atm to the turbo regime, saved to $VLD_RESULTS_DIR/figures/pumpdown_normal.png, and show it to me.
```

Acceptance:
- [ ] All 6 tests pass
- [ ] The figure shows the roughing stage, the crossover, and the turbo stage on a log pressure axis
- [ ] Time to reach 1e-3 Pa looks physically plausible for a 50 L chamber (minutes to tens of minutes, not seconds or days)

---

## Phase 2 — Fault library and batch generator

```
Implement faults.py and generate.py.
- Six fault classes from CLAUDE.md, single fault per scenario, parameters sampled log-uniform with chamber-to-chamber variation; seed everything so a run is reproducible from (seed, n).
- Each scenario stores: parameters, label, pump-down curve (log-spaced time samples), RoR curve (1 s samples, 300 s), with gauge noise.
- Parallel generation with joblib (`--workers auto` = CPU count). Write Parquet files in chunks to the --out folder plus a manifest.json (seed, n, git commit, machine, start/end time, duration).
- `vld generate` prints a progress bar and the total duration at the end.
Run a 200-scenario test locally and plot 3 example curves per class in one MATLAB-style grid figure.
```

Acceptance:
- [ ] Example grid shows visibly different RoR shapes per class (linear vs curving vs levelling)
- [ ] Same seed → identical data on laptop and Mac
- [ ] `manifest.json` records machine and duration

### Dual-machine benchmark (do this right after Phase 2)
On the laptop:
```
uv run vld generate --n 1000 --workers auto --seed 1 --out $env:VLD_DATA_DIR/bench-laptop
```
From the laptop, on the Mac:
```
.\scripts\mac_job.ps1 -Name bench-mac -Command "uv run vld generate --n 1000 --workers auto --seed 1 --out `$VLD_DATA_DIR/bench-mac"
```
Then ask Claude Code:
```
Read both manifest.json files in the synced data folder (bench-laptop and bench-mac), compare durations and scenarios/second, and append both rows to handoff/machines.md benchmark table. Recommend where the 10,000-scenario run should go.
```

---

## Phase 3 — Diagnosis: rule baseline vs ML

```
Implement features.py and diagnose.py.
Features (document each in one line): time to reach 1 Pa, 1e-2 Pa, 1e-3 Pa; pressure at end of pump-down; late-stage log-log slope; RoR initial slope; RoR slope ratio (last 60 s / first 60 s); RoR curvature; RoR levelling indicator.
1. A rule-based baseline written the way an equipment engineer would troubleshoot (e.g. linear RoR → real leak; decaying RoR → outgassing; levelling RoR → virtual leak; slow but clean RoR → pump or restriction, separated by crossover behaviour).
2. An ML classifier (scikit-learn gradient boosting or random forest) on the same features, stratified train/validation/test split, no test-set tuning.
3. Report: accuracy and macro-F1 for both, two confusion matrices side by side (MATLAB style), feature importance, and the 10 most confusing test cases with their curves.
4. Save the trained model with its feature list and git commit.
Write the results to $VLD_RESULTS_DIR/<run-id>/ and give me a short plain-English summary of where each method fails.
```

Run the full 10,000 scenarios + training on the Mac:
```
.\scripts\mac_job.ps1 -Name full-10k -Command "uv run vld generate --n 10000 --workers auto --seed 42 --out `$VLD_DATA_DIR/full-10k && uv run vld diagnose --data `$VLD_DATA_DIR/full-10k --out `$VLD_RESULTS_DIR/full-10k"
```

Acceptance:
- [ ] ML beats the rule baseline on the test set, and the report says by how much
- [ ] Confusion is explained physically (e.g. degraded pump vs restriction overlap)
- [ ] Benchmark row for the 10k run added to `handoff/machines.md`

---

## Phase 4 — Interactive demo (MATLAB look)

```
Build a static web demo in demo/ (single index.html + JS, no build step, Plotly from a CDN) that looks like a MATLAB figure window: grey figure background, white axes, MATLAB colors, a "uicontrol"-style side panel.
- Sliders: chamber volume, roughing pump speed, turbo pump speed, line diameter/length, leak rate, outgassing q1 and α, virtual leak on/off.
- Plots: pump-down curve (log P vs t) and RoR curve; Torr/Pa toggle.
- "Run rate-of-rise test" and "Diagnose" buttons; diagnosis uses the rule baseline, ported to JS.
- Port the ODE to JS with a simple adaptive stiff-friendly integrator. Add a parity test: export 5 reference curves from Python to demo/golden/*.json and check in pytest (via a small Node script or by re-running the JS logic) that the JS curves match Python within 2 % in log pressure.
Open it in the browser and show me a screenshot.
```

Acceptance:
- [ ] Looks like MATLAB at a glance
- [ ] JS vs Python parity test passes
- [ ] Moving the leak slider visibly changes the RoR from curved to linear

---

## Phase 4b — Parametric chamber in FreeCAD

Can run any time after Phase 1; placed here so the Phase 4 demo exists to receive the 3D tab. Install FreeCAD first (SETUP.md) and set `VLD_FREECADCMD` in `.env`.

```
Build the parametric chamber in FreeCAD and make it the source of the chamber geometry for the simulator. Follow the "CAD, technical drawing and rendering" section of CLAUDE.md.
1. src/vld/chamber.py: a `ChamberGeometry` dataclass (mm): inner diameter, height, wall thickness, pump-port diameter, pump-line length, gauge-port diameter, gate-valve body length, flange sizes (standard ISO-K / ISO-KF nominal sizes; cite the standard; flag anything unverified). Methods: analytical inner volume (cylinder plus port stubs) in m³, pump-line (d, L) in SI, and load/save JSON. This is the only place where mm becomes m.
2. cad/build_chamber.py, run with FreeCADCmd: read cad/geometry.json and build the named parts listed in CLAUDE.md (Part workbench through Python), plus the cavity as a separate solid. Save cad/out/chamber.FCStd, export chamber.step and chamber.stl, cavity.stl, and one STL per part into cad/out/parts/.
3. `vld cad`: write cad/geometry.json from ChamberGeometry, call FreeCADCmd (VLD_FREECADCMD), print the analytical volume, the FreeCAD shape volume and the STL volume. Fail with a clear message if FreeCAD is missing or the script errors.
4. Tests (use the optional `cad` dependency group with trimesh; skip if FreeCAD is not installed): FreeCAD cavity volume within 0.5 % of analytical, cavity.stl volume within 2 %. Also: simulate.py takes volume and pump-line (d, L) from ChamberGeometry; a larger chamber diameter gives a longer pump-down time, a narrower pump line gives a longer one.
5. Demo: add a "3D" tab (three.js from a CDN, no build step) built from the same parameters, with sliders for diameter, height and pump-line diameter, MATLAB-grey background. Parity check: JS volume equals Python volume within 0.5 %.
Show me the test output and a screenshot of the model opened in FreeCAD.
```

Acceptance:
- [ ] `uv run vld cad` creates .FCStd, .step, .stl and the part STLs
- [ ] `chamber.step` opens in FreeCAD with all named parts
- [ ] Cavity volume checks pass
- [ ] Changing the diameter in one JSON changes the drawing geometry and the pump-down curve

---

## Phase 4c — Technical drawing ("gambar teknik") with FreeCAD TechDraw

Laptop only: TechDraw PDF export needs the FreeCAD GUI.

```
Create cad/make_drawing.py that builds the technical drawing of the chamber with FreeCAD TechDraw from cad/out/chamber.FCStd (or chamber.step).
- A3 landscape page, ISO first-angle projection with the projection symbol, drawn to a sensible standard scale (state it).
- Views: front, top, right side, one isometric, and a section A-A through the pump port. Centerlines on cylinders and ports.
- Dimensions in mm taken from geometry.json: inner diameter, overall height, wall thickness, pump-port and gauge-port diameters, pump-line length, flange outer diameters. No overlapping or duplicated dimensions.
- Item balloons plus a parts list (item, name, nominal size, quantity).
- Title block: project name, author (Afif Cahya Kautsar), date, scale, units (mm), projection, drawing number, and a note: "Nominal dimensions of a simulation model. Not for manufacture."
- Export cad/out/chamber_drawing.pdf and chamber_drawing.svg.
Run it in GUI mode (FreeCAD opens the file, the script exports and closes): `& "<path to FreeCAD.exe>" cad\make_drawing.py`. Headless FreeCADCmd cannot export TechDraw pages. If the script does not close itself, make it call the exit function at the end; if the GUI-mode script launch fails, tell me and give the manual steps instead of guessing.
Add `vld drawing` to wrap this command. Show me the PDF pages as images.
```

Acceptance:
- [ ] PDF opens and all dimensions are readable at A3
- [ ] Every dimension equals the value in geometry.json (spot-check five)
- [ ] Section view shows the pump port clearly
- [ ] Title block states projection, scale and units

---

## Phase 4d — Blender rendering (hero, turntable, exploded view)

```
Create render/blender_scene.py (run as `blender -b -P render/blender_scene.py -- <args>`) and a `vld render` command that wraps it.
Scene:
- Import every STL in cad/out/parts/ and assign materials by part name: brushed stainless steel (body, lid, flanges, pipe), dark anodised aluminium (gate valve), glass or dark window if a viewport exists, matte black (gauge), rubber (feet). Procedural materials only; no downloaded textures.
- Studio lighting with area lights and a simple world gradient, floor with soft shadow, camera presets: hero, top, side.
- Cycles, adaptive sampling, OpenImageDenoise, modest sample counts first; Cycles device from `--cycles-device` (OPTIX or METAL or CPU), default from VLD_CYCLES_DEVICE.
Modes (`--mode`): `hero` (one 3840x2160 PNG), `turntable` (120 frames, 1920x1080, 360° orbit), `exploded` (120 frames: parts move apart along their axes with easing, hold, then reassemble).
Options: `--frames A-B` renders only that range; output file names are `frame_0001.png` style so different machines never write the same file; output folder `$VLD_RESULTS_DIR/renders/<mode>/`.
`vld render` must print time per frame and total time, and append a row to the render benchmark table in `handoff/machines.md` when `--log-benchmark` is given.
Test on one frame first and show me the hero image.
```

### Laptop + Mac split-render test (the dual-machine experiment)
Follow `MACHINE_PLAN.md`, section "Split-render protocol". In short:
1. One-frame timing test on each machine → seconds per frame.
2. Compute the split so both machines finish together.
3. Compare wall-clock time: laptop alone, Mac alone, both in parallel.
4. Encode the video with ffmpeg only after Syncthing shows Up to Date on both machines and the frame count is complete.

Acceptance:
- [ ] Hero image looks like a product render, not a flat grey model
- [ ] Turntable and exploded animation play smoothly (30 fps)
- [ ] Benchmark rows for both machines in the render table
- [ ] Parallel run is faster than the faster single machine; the speed-up is written down

---

## Phase 5 — README and portfolio one-pager

```
Write README.md for recruiters first, engineers second:
1. Headline figure: normal vs leaking chamber pump-down + RoR, one image, next to the Blender hero render, and links to the technical drawing PDF and the exploded-view video.
2. The one-line pitch and three bullet results (accuracy of baseline vs ML, scenarios generated, laptop vs Mac speed).
3. "How it works" in one paragraph of physics, with the gas-balance equation.
4. How to run (uv sync, three commands).
5. Limitations and next steps (single fault only, lumped model, no real sensor data yet).
Also create docs/one-pager.md: a half-page summary I can paste into a CV portfolio section.
```

Acceptance:
- [ ] A non-engineer understands the first screen of the README
- [ ] Every number in the README comes from a results file, not typed by hand
