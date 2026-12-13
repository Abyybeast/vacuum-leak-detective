# Prompts for Claude Code — paste one phase at a time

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

## Phase 5 — README and portfolio one-pager

```
Write README.md for recruiters first, engineers second:
1. Headline figure: normal vs leaking chamber pump-down + RoR, one image.
2. The one-line pitch and three bullet results (accuracy of baseline vs ML, scenarios generated, laptop vs Mac speed).
3. "How it works" in one paragraph of physics, with the gas-balance equation.
4. How to run (uv sync, three commands).
5. Limitations and next steps (single fault only, lumped model, no real sensor data yet).
Also create docs/one-pager.md: a half-page summary I can paste into a CV portfolio section.
```

Acceptance:
- [ ] A non-engineer understands the first screen of the README
- [ ] Every number in the README comes from a results file, not typed by hand
