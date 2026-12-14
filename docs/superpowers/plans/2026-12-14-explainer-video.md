# Explainer Video Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A 3:00–4:00, 1920×1080, 30 fps silent-friendly explainer video of Vacuum Leak Detective (text on screen, music, sound effects), its `.srt` subtitles, and a short README loop.

**Architecture:** One timeline file (`video/timeline.json`) names every section and scene with its frame count; Python, Blender and Remotion all read it. Python (`vld.video`) simulates the case-study and cause curves, renders MATLAB-style chart frame sequences, and resolves the on-screen text (`video/script.json`, numbers only as `{placeholders}`) into `captions.json` + `.srt`. Blender (`video/blender/scenes.py`, run through the existing `vld.render` runner) renders the 3D scenes split laptop/Mac. Remotion (`video/remotion/`) composes clips, charts, captions, terminal and demo captures and audio into the final MP4.

**Tech Stack:** Python 3.12 (numpy, scipy, matplotlib, existing `vld`), Blender 5.3 Cycles (OPTIX laptop, METAL Mac), Node 24 + Remotion 4 + React + TypeScript, Playwright (Node, for the demo capture), ffmpeg.

**Spec:** `docs/superpowers/specs/2026-12-14-explainer-video-design.md`

## Global Constraints

- All on-screen text in English. Pressure in Torr. Charts in the `vld.plotting` MATLAB look.
- Every number on screen comes from `docs/media/numbers.json` or `video_numbers.json` (written by code); the only other source is captured command output, shown verbatim.
- Data is said to be simulated; 3D gas, props and leak check carry an "Illustration" label; the 79.0 % real_leak recall note appears in the case study.
- Output 1920×1080, 30 fps, H.264 + AAC, 3:00–4:00, under 200 MB; README loop MP4 6–10 s under 5 MB.
- Render budget about 6 h wall-clock, laptop + Mac split by measured speed, one file per frame, `--resume`; only the laptop writes `handoff/machines.md`.
- Large outputs only under `$VLD_RESULTS_DIR/video/`; never in git. `video/remotion/node_modules/` and `video/build/` are gitignored.
- No change to `ChamberGeometry`, `cad/` or the physics. Props live only in `video/blender/`.
- Audio CC0 or CC-BY only; each download needs the author's yes (filename, source, licence); every file in `video/CREDITS.md`.
- The GitHub URL on the closing card comes from `video/timeline.json` field `github_url` (placeholder `github.com/<username>/vacuum-leak-detective` until the author publishes).
- Ask the author before any new dependency beyond Remotion/React/TypeScript and Playwright, and before any commit.

## Review Focus

1. A placeholder in `script.json` whose key is missing from both numbers files: the build must fail naming the key, not print `{key}` on screen.
2. Frame ranges split across two machines: a missing or zero-byte frame must be detected before Remotion assembles (count check per scene against `timeline.json`).
3. Chart frame sequences and Blender scenes whose length differs from `timeline.json`: Remotion must fail loudly, not freeze or cut.
4. The case-study leak rate: if the ML model does not say real_leak at 2e-5 Pa·m³/s, the chosen rate and the reason must be written to `video_numbers.json`, and the caption must use that rate.
5. Text too small for a phone: captions at least 42 px on 1080p, checked on one exported still per section.

---

### Task 1: Fresh-clone check and repo fixes

**Files:**
- Create: `scripts/fresh_clone_check.ps1`
- Modify: whatever the check shows broken (record each fix in the commit message)

**Interfaces:**
- Produces: a passing clean-clone run of `uv sync`, `uv run vld generate --n 1000 --workers auto --out <tmp>/data/run-1`, `uv run vld diagnose --data <tmp>/data/run-1 --out <tmp>/results/run-1`, `uv run pytest -q`, and the demo page loading with no console errors.

- [ ] **Step 1:** Write `scripts/fresh_clone_check.ps1 -Source <path-or-url>`: clones into `$env:TEMP\vld-fresh-<stamp>`, runs the commands above with `VLD_DATA_DIR`/`VLD_RESULTS_DIR` pointed inside the temp folder, saves each command's stdout to `video/build/terminal/<n>-<name>.txt` in the original checkout, exits non-zero on the first failure.
- [ ] **Step 2:** Run `powershell -File scripts/fresh_clone_check.ps1 -Source D:\github\vacuum-leak-detective`. Expected: all steps OK. Open `demo/index.html` from the clone in the built-in browser; expected: curves render, Diagnose returns a label, no console errors.
- [ ] **Step 3:** Fix every failure in the original repo (for example a missing `.env.example` step, a gitignored file the demo needs), rerun until clean.
- [ ] **Step 4:** Ask the author, then commit: `git add scripts/fresh_clone_check.ps1 <fixes>; git commit -m "Fresh-clone check script and fixes"`.

### Task 2: Timeline, script and caption resolver

**Files:**
- Create: `video/timeline.json`, `video/script.json`, `src/vld/video/__init__.py`, `src/vld/video/captions.py`
- Modify: `src/vld/cli.py` (add `video` sub-app with `captions`), `.gitignore` (`video/build/`, `video/remotion/node_modules/`, `video/remotion/out/`)
- Test: `tests/test_video_captions.py`

**Interfaces:**
- Produces:
  - `video/timeline.json`: `{"fps": 30, "width": 1920, "height": 1080, "github_url": "...", "sections": [{"id": "hook"|"causes"|"how"|"use"|"case"|"close", "scenes": [{"id": str, "frames": int, "source": "blender"|"chart"|"remotion"|"capture"|"existing"}]}]}`. Totals: hook 450, causes 1800 (five 330-frame beats + 150 intro), how 1200, use 1500, case 1350, close 600 frames → 6900 frames = 3:50.
  - `video/script.json`: `[{"scene": str, "start": int, "end": int, "text": str, "style": "title"|"caption"|"lower_third"|"callout"|"note"}]`, frames relative to the scene; numbers only as `{key}`.
  - `load_numbers(media: Path, video_build: Path) -> dict[str, str]` (merges `numbers.json["readme"]` and `video_numbers.json["captions"]`; duplicate keys are an error).
  - `resolve(script: list[dict], numbers: dict[str, str]) -> list[dict]` raising `KeyError` naming the key.
  - `to_srt(captions: list[dict], timeline: dict) -> str` (absolute times from scene offsets).
  - `vld video captions` writes `video/build/captions.json` and `video/build/explainer.srt`.

- [ ] **Step 1: Write the failing tests**

```python
def test_resolve_fills_placeholders():
    out = resolve([{"scene": "how", "start": 0, "end": 60, "text": "ML {ml_accuracy}", "style": "caption"}],
                  {"ml_accuracy": "87.7 %"})
    assert out[0]["text"] == "ML 87.7 %"

def test_resolve_names_missing_key():
    with pytest.raises(KeyError, match="rules_accuracy"):
        resolve([{"scene": "how", "start": 0, "end": 1, "text": "{rules_accuracy}", "style": "caption"}], {})

def test_script_has_no_bare_digits():
    # digits only inside {placeholders}; "3D" and "H.264"-style tokens are not allowed either
    for item in json.loads(Path("video/script.json").read_text("utf-8")):
        assert not re.search(r"\d", re.sub(r"\{[a-z0-9_]+\}", "", item["text"])), item

def test_script_scenes_exist_and_fit():
    tl = json.loads(Path("video/timeline.json").read_text("utf-8"))
    frames = {s["id"]: s["frames"] for sec in tl["sections"] for s in sec["scenes"]}
    for item in json.loads(Path("video/script.json").read_text("utf-8")):
        assert item["scene"] in frames and 0 <= item["start"] < item["end"] <= frames[item["scene"]]

def test_timeline_length_between_3_and_4_minutes():
    tl = json.loads(Path("video/timeline.json").read_text("utf-8"))
    total = sum(s["frames"] for sec in tl["sections"] for s in sec["scenes"])
    assert 180 * 30 <= total <= 240 * 30

def test_srt_times_are_absolute():
    # second scene's caption at frame 0 starts at the first scene's length
```

- [ ] **Step 2:** `uv run pytest tests/test_video_captions.py -q` → FAIL (module missing).
- [ ] **Step 3:** Implement `captions.py` and the CLI. Write `script.json` with every caption of the storyboard (spec sections 1–6), numbers as placeholders (`{ml_accuracy}`, `{rules_accuracy}`, `{n_scenarios}`, `{leak_rate}`, `{ror_ratio}`, `{ml_weakest}`, `{t_iso_min}`, `{ror_duration_s}`, `{p_cross_pa}`, `{case_leak_rate}`, `{case_ml_label}`, `{case_ml_p}`, `{case_rules_label}`, `{small_run_n}`, `{render_speedup}` …). Constants such as 30 min, 300 s, 13 Pa become keys written by Task 3.
- [ ] **Step 4:** `uv run pytest tests/test_video_captions.py -q` → PASS (the numbers-dependent run is exercised in Task 3).
- [ ] **Step 5:** Ask, then commit.

### Task 3: Case study and video numbers

**Files:**
- Create: `src/vld/video/case.py`
- Modify: `src/vld/cli.py` (`vld video numbers`)
- Test: `tests/test_video_case.py`

**Interfaces:**
- Consumes: `faults.build_system`, `generate.run_scenario`, `features.extract`, `diagnose.RuleBaseline`, `diagnose.load_model`, `portfolio.headline_case`.
- Produces:
  - `default_params(q_leak: float = 0.0) -> dict` — a `faults.sample_params`-shaped dict whose values reproduce `simulate.default_system()` (volume, area, pumps, lines from `ChamberGeometry`; gauge scales 1.0, `gauge_noise` 0.02, `t_iso` 1800).
  - `diagnose_case(params: dict, model_path: Path, seed: int = 7) -> dict` → `{"ml_label", "ml_p", "rules_label"}` (one noisy run, rules rebuilt from `model["rules_limits"]`).
  - `choose_leak(model_path, start=2e-5) -> tuple[float, dict, str]` — returns 2e-5 if ML says real_leak, else the first of `[1e-5, 3e-5, 5e-6, 4e-5]` that does, with a reason string.
  - `vld video numbers` writes `video/build/video_numbers.json`: `{"captions": {key: str}, "values": {...}, "sources": {...}, "case_reason": str}` including the small-run numbers parsed from `video/build/terminal/*diagnose*.txt` (Task 1).

- [ ] **Step 1: Write the failing tests**

```python
def test_default_params_reproduce_default_system():
    a = simulate.pumpdown(faults.build_system(default_params()), t_end=1800).p[-1]
    b = simulate.pumpdown(simulate.default_system(), t_end=1800).p[-1]
    assert a == pytest.approx(b, rel=1e-6)

def test_leak_params_raise_ror_by_q_over_v():
    # noise-free run: slope difference == q_leak / volume within 2 %

def test_diagnose_case_returns_known_labels(tmp_path):
    # skip if results/full-10k/model.joblib is absent; labels in faults.FAULTS, 0 <= ml_p <= 1
```

- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement. `default_params` must pass the reproduction test exactly; take the roughing/turbo line `d, L` from `ChamberGeometry().rough_line()` / `.pump_line()`.
- [ ] **Step 4:** Run → PASS. Then `uv run vld video numbers` and `uv run vld video captions`; expected: no KeyError, `explainer.srt` written. Print the chosen leak rate and both labels; if the case is not 2e-5, tell the author before continuing.
- [ ] **Step 5:** Ask, then commit.

### Task 4: Chart frame sequences

**Files:**
- Create: `src/vld/video/charts.py`
- Modify: `src/vld/plotting.py` (add `reveal` support), `src/vld/cli.py` (`vld video charts [--only ID]`)
- Test: `tests/test_video_charts.py`

**Interfaces:**
- Consumes: `timeline.json` chart scenes, `case.default_params`, `faults` mid-range fault values: real_leak q_leak 2e-5 (or Task 3's choice), high_outgassing q1×10 with alpha 0.75, virtual_leak v_trap 5e-6 m³ and tau 400 s, degraded_pump turbo speed_factor 0.4, restriction turbo conductance_factor 0.15.
- Produces: `render_sequence(scene_id: str, out: Path, frames: int, size=(1920, 1080)) -> int` writing `frame_0001.png…`; scene ids `chart_<cause>` (normal vs cause: pump-down + RoR, 2 panels), `chart_ror_shapes` (normalized RoR of leak / outgassing / virtual leak with labels "straight", "slowing", "levelling"), `chart_case_before_after` (case RoR vs normal vs after fix). Output `$VLD_RESULTS_DIR/video/charts/<scene_id>/`. Curves reveal linearly over the first 70 % of the scene, then hold; last frame equals the static figure.

- [ ] **Step 1: Write the failing tests**

```python
def test_sequence_length_matches_timeline(tmp_path):
    n = render_sequence("chart_real_leak", tmp_path, frames=12, size=(480, 270))
    assert n == 12 and len(list(tmp_path.glob("frame_*.png"))) == 12

def test_first_frame_shows_less_curve_than_last(tmp_path):
    # count non-background pixels of the fault colour #D95319: frame 1 < frame 12

def test_every_chart_scene_in_timeline_is_known():
    # each timeline scene with source "chart" is accepted by render_sequence
```

- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement with matplotlib Agg; draw the full axes once and update line data per frame for speed.
- [ ] **Step 4:** Run → PASS; then `uv run vld video charts`; look at the last frame of each scene and show the author one of them.
- [ ] **Step 5:** Ask, then commit.

### Task 5: Blender video scenes

**Files:**
- Create: `video/blender/scenes.py`, `video/blender/props.py`
- Modify: `src/vld/render.py` (`run_script(script: Path, scene: str, out, frames, device, samples, percent, resume, ...)`, with `run` calling it unchanged), `src/vld/cli.py` (`vld video blender --scene ID --frames A-B [--samples N] [--percent P] [--resume] [--log-benchmark]`)
- Test: `tests/test_video_blender.py`

**Interfaces:**
- Consumes: `render/blender_scene.py` helpers by import (`import_parts`, `make_materials`, `make_world`, `make_lights`, `make_floor`, `setup_cycles`) — the Blender script adds `render/` to `sys.path`; frame counts from `timeline.json` scenes with `source: "blender"`.
- Produces: scenes `hook_gauge`, `cause_real_leak`, `cause_outgassing`, `cause_virtual_leak`, `cause_degraded_pump`, `cause_restriction`, `case_leak_check`, `case_fix`, frames written to `$VLD_RESULTS_DIR/video/blender/<scene>/frame_NNNN.png` at 1920×1080, same `VLD_FRAME`/`VLD_RENDER_OK` protocol as `blender_scene.py`.
- Props (procedural, existing materials): cut-away of body and lid (boolean with a box, front-left quarter removed); gas molecules as instanced emissive spheres (geometry nodes, point count scaled by log10 of the scene's pressure curve from `video_numbers.json`, colour per source: wall gas `#EDB120`, leak air `#D95319`, trapped gas `#7E2F8E`); turbo pump body under the gate valve with rotating rotor (speed animated, slow in `cause_degraded_pump`); pinched spool in `cause_restriction`; screw with trapped pocket in the body wall (`cause_virtual_leak`); lid O-ring as a torus in the lid flange gap with a glowing leak point; helium leak detector (box + hose + sniffer wand) moving along the lid flange in `case_leak_check`, beeping light at the leak; new O-ring swap in `case_fix`.

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.skipif(not HAS_BLENDER, reason="needs Blender")
@pytest.mark.parametrize("scene", BLENDER_SCENES)  # from timeline.json
def test_scene_renders_one_tiny_frame(tmp_path, scene):
    res = render.run_script(VIDEO_SCRIPT, scene, tmp_path, frames="1-1", samples=4, percent=10)
    assert len(res.frames) == 1 and res.frames[0].path.stat().st_size > 1000

def test_run_still_works_for_existing_modes():  # existing test_render tests stay green
```

- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement `run_script` (refactor of `run`), then `scenes.py`/`props.py` scene by scene. After each scene, render frame 1, middle and last at 50 % and look at them; show the author `hook_gauge` and `cause_real_leak` stills before building the rest.
- [ ] **Step 4:** Run all tests → PASS (`uv run pytest -q`).
- [ ] **Step 5:** Ask, then commit.

### Task 6: Benchmark and production renders (laptop + Mac)

**Files:** none in git; rows in `handoff/machines.md`.

- [ ] **Step 1:** Push code to `mac`. Render frame 2 of every Blender scene at final settings (1920×1080, start at 128 samples, denoise on) on both machines; record sec/frame per scene.
- [ ] **Step 2:** Compute total time = Σ frames × combined rate; pick samples (64–256) so the parallel run is about 6 h; split each scene's frames by `N·(1/t_L)/(1/t_L+1/t_M)`.
- [ ] **Step 3:** Start the Mac share with `scripts/run_job.sh` and the laptop share in the background, both `--resume`; check that the laptop is on mains power and will not sleep.
- [ ] **Step 4:** When both finish, verify each scene's frame count equals `timeline.json` and no file is zero bytes or a `*.sync-conflict-*`; append benchmark rows from the laptop.

### Task 7: Demo and terminal capture

**Files:**
- Create: `video/remotion/capture/demo.mjs` (Playwright), `video/capture.md` (what is captured and how)
- Modify: `video/remotion/package.json` (devDependency `playwright`, approved by the author first)

**Interfaces:**
- Consumes: `demo/index.html` served by `python -m http.server`; terminal logs from Task 1.
- Produces: `$VLD_RESULTS_DIR/video/capture/demo/frame_NNNN.png` (1920×1080, 30 fps, scripted: load page, move the leak-rate slider from 0 to the case value over 3 s, wait for the curves, press Diagnose, hold), and `video/build/terminal/*.txt` used verbatim by Remotion's terminal component.

- [ ] **Step 1:** Ask the author to approve the `playwright` devDependency and its Chromium download (size, source).
- [ ] **Step 2:** Write `demo.mjs`: fixed viewport 1920×1080, deviceScaleFactor 1, one screenshot per frame with `page.clock` fast-forwarded by 1/30 s between frames so motion is smooth and deterministic.
- [ ] **Step 3:** Run it; expected: frame count equals the `use_demo` scene in `timeline.json`; look at frames 1, middle, last.

### Task 8: Audio selection

**Files:**
- Create: `video/CREDITS.md`, `video/audio.json` (`[{"id", "file", "source_url", "licence", "author", "use": "music"|"sfx", "scene"?: str, "at"?: int}]`)

- [ ] **Step 1:** Search CC0/CC-BY sources for: one calm modern instrumental (3:30–4:30 or loopable), and sfx: valve close, gauge tick, air hiss, sniffer beep, soft whoosh.
- [ ] **Step 2:** Present the shortlist (title, source, licence, size, length) to the author; download only the ones approved, into `$VLD_RESULTS_DIR/video/audio/`.
- [ ] **Step 3:** Fill `audio.json` and `CREDITS.md`; ask, then commit both.

### Task 9: Remotion project and assembly

**Files:**
- Create: `video/remotion/` (`package.json`, `tsconfig.json`, `remotion.config.ts`, `src/Root.tsx`, `src/Explainer.tsx`, `src/theme.ts`, `src/components/{Caption,LowerThird,Callout,Title,Terminal,Equation,FrameSequence,IllustrationBadge}.tsx`, `src/sections/{Hook,Causes,How,Use,Case,Close}.tsx`, `src/load.ts`), `video/README.md`
- Test: `video/remotion/src/load.test.ts` (node --test or vitest via Remotion's template), `tests/test_video_assets.py`

**Interfaces:**
- Consumes: `video/timeline.json`, `video/build/captions.json`, `video/audio.json`, frame sequences under `$VLD_RESULTS_DIR/video/` (served to Remotion with `staticFile` from a `public/` junction created by `video/README.md`'s setup step), existing `turntable.mp4`, `exploded.mp4`, `hero.jpg`, `chamber_drawing.png`.
- Produces: composition `Explainer` (6900 frames, 1920×1080, 30 fps) and `ReadmeLoop` (240 frames, a cut of the cause and case scenes); `npm run render` → `$VLD_RESULTS_DIR/video/vacuum-leak-detective-explainer.mp4`; `npm run loop` → `docs/media/explainer_loop.mp4`.
- Theme: Inter (SIL OFL, bundled via `@remotion/google-fonts/Inter`), weights 400/700; caption ≥ 42 px; colours `#0072BD`, `#D95319`, `#F0F0F0`, background `#14171C`; motion 200–400 ms ease-out.

- [ ] **Step 1: Write the failing tests**

```ts
test("timeline total matches Explainer duration", ...)        // 6900
test("every scene with a frame source has its frame count", ...) // reads a manifest written by `vld video check`
```

```python
def test_assets_complete():  # `vld video check`: every blender/chart/capture scene folder has exactly timeline frames, none zero bytes
```

- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Ask the author before `npm install` (Remotion 4, React 18, TypeScript, `@remotion/google-fonts`). Build sections one by one; preview each in Remotion Studio and export one still per section at full size.
- [ ] **Step 4:** Tests PASS; `npm run render`; check duration 3:00–4:00, size < 200 MB, audio present (`ffprobe`); `npm run loop`, size < 5 MB.
- [ ] **Step 5:** Ask, then commit (code, not media except `docs/media/explainer_loop.mp4`).

### Task 10: Review, README loop and hand-off

**Files:**
- Modify: `README.md` (loop under the headline table, "Explainer video on LinkedIn" link placeholder), `tests/test_portfolio.py` if the README numbers change.

- [ ] **Step 1:** Watch the full MP4 muted and with sound; export 6 stills, one per section, and check them at phone width (390 px); fix anything unreadable.
- [ ] **Step 2:** Run `scripts/fresh_clone_check.ps1` again; `uv run pytest -q`; `npm test` in `video/remotion`.
- [ ] **Step 3:** Send the author the MP4, the `.srt` and the stills; ask for review.
- [ ] **Step 4:** After approval: ask, then commit. Publishing to GitHub and the final closing card wait for the author's username and go-ahead (Global Constraints).
