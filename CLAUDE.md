# Vacuum Leak Detective — project brief for Claude Code

## One-line pitch
"How long does a vacuum chamber take to reach base pressure, and if it is slow, is it a leak, outgassing, a virtual leak, a weak pump, or a restriction?" — answered with a physics simulator, a rate-of-rise test, and a diagnosis model trained on 10,000 simulated chambers.

Audience: recruiters (must get it in 30 seconds from one plot) and equipment engineers (must survive technical questions). Author: Afif Cahya Kautsar, physics (UGM) + EE Semiconductor Vacuum Process Program (Da-Yeh University).

## Hard rules
- All code, comments, plots, on-screen text, reports and commit messages in **English**.
- Interactive figures must **look like MATLAB**: white axes on light-grey figure background (#F0F0F0), MATLAB default line colors in order (#0072BD, #D95319, #EDB120, #7E2F8E, #77AC30, #4DBEEE, #A2142F), box on, grid on with light dotted lines, Helvetica/Arial, log-scale pressure axis.
- Internal units are **SI**: Pa, m³, m³/s, Pa·m³/s, seconds. Display pressure in **Torr by default with a Pa toggle** (1 Torr = 133.322 Pa). Never mix units inside the physics core.
- Every physics formula in the code gets a comment with its source (e.g. O'Hanlon, *A User's Guide to Vacuum Technology*, chapter/eq.). If you are not sure of a constant, say so in a TODO and flag it to the user; never invent one.
- Keep it simple. Prefer a small, finished, well-tested feature over a large unfinished one. Ask before adding a dependency not listed in pyproject.toml.
- Never commit data, results, `.env` or `.venv`. Large files live in the synced data folder (see Paths).

## Physics model (v1)
Chamber gas balance (lumped, single volume):

    V dP/dt = Q_out(t) + Q_leak + Q_virt(t) + Q_perm − S_eff(P) · (P − P_ult)

- `S_eff = S_p·C / (S_p + C)` — pump speed seen through the line conductance.
- Line conductance, air at 20 °C, transitional approximation `C = C_visc + C_mol`:
  - `C_mol ≈ 12.1·d³/L` [L/s, d and L in cm]
  - `C_visc ≈ 180·d⁴·P̄/L` [L/s, cm, Torr] — **verify both coefficients against O'Hanlon before use**.
- Two-stage pumping: roughing pump from atmosphere to crossover pressure (default 13 Pa ≈ 0.1 Torr), then turbo pump. Each pump has speed `S_p` and ultimate pressure `P_ult`.
- Outgassing (unbaked stainless steel default): `Q_out(t) = q1 · A · (t1 / t)^α`, t1 = 3600 s, α ≈ 1 (metals; 0.5 for water/polymer diffusion). Start the time origin after a small t_min to avoid the singularity.
- Real leak: constant `Q_leak` (choked flow from atmosphere, valid while P ≪ 1 atm).
- Virtual leak: trapped volume `V_t` behind a small conductance `C_v`: `Q_virt = C_v (P_t − P)`, `V_t dP_t/dt = −Q_virt`.
- Rate-of-rise (RoR) test: at `t_iso`, close the gate valve (S_eff → 0) and record P for 300 s.
  - real leak → linear rise, slope = Q_leak / V
  - outgassing → slope decreasing with time
  - virtual leak → rise that levels off as P → P_t
- Gauge model: multiplicative noise (Pirani above ~0.1 Pa, ion gauge below; default ±10 %), finite resolution, sample every 1 s.
- Solve with `scipy.integrate.solve_ivp`, stiff method (`LSODA` or `BDF`), in log-pressure if it helps stability.

## Fault classes (single fault per scenario in v1)
`normal`, `real_leak`, `high_outgassing`, `virtual_leak`, `degraded_pump` (S_p × 0.2–0.7), `restriction` (C × 0.05–0.3). Parameters drawn from log-uniform ranges with chamber-to-chamber variation so that classes overlap realistically.

## Repository layout
```
vacuum-leak-detective/
├── CLAUDE.md, README.md, SETUP.md, pyproject.toml, uv.lock
├── src/vld/
│   ├── units.py        # Pa/Torr conversion
│   ├── physics.py      # gas loads, conductance, ODE right-hand side
│   ├── simulate.py     # pump-down + RoR runs, gauge model
│   ├── faults.py       # fault library + parameter sampling
│   ├── generate.py     # batch scenario generation (parallel)
│   ├── features.py     # curve features
│   ├── diagnose.py     # rule baseline + ML classifier
│   ├── plotting.py     # MATLAB-style matplotlib helpers
│   └── cli.py          # `vld` command line
├── tests/              # pytest; physics sanity tests first
├── demo/               # interactive web demo (static, MATLAB look)
├── notebooks/          # optional exploration only
└── scripts/            # setup + dual-machine job scripts
```

## Paths and machines
Two machines share work. Code goes through **git**; data and results go through the **Syncthing** folder `handoff`.

- Read paths from `.env` (never hard-code). Variables: `VLD_DATA_DIR`, `VLD_RESULTS_DIR`, `VLD_MACHINE` (`laptop` or `macmini`).
- Laptop (HP Victus, Windows): interactive work, coding, demo, figures. Claude Code runs here.
- Mac mini M6 (macOS, always on, 12 cores, 16 GB, SSH alias `macmini`, user `afifcahyakautsar`): batch generation of 10,000 scenarios, model training, long runs. Code is pushed to `~/Projects/vacuum-leak-detective` (git remote `mac`); jobs are started from the laptop with `scripts/mac_job.ps1` (SSH + nohup/caffeinate). Results appear in the synced folder `~/handoff`.
- After each batch job, append one row to the `## Benchmarks` table in `handoff/machines.md` (columns: date, task type, machine, input size, duration, notes; put the worker count in notes).
- Keep RAM and disk use low: use `--workers auto` (see `src/vld/resources.py`), never sync `.venv`, write Parquet in chunks.

## Commands
- Setup: `scripts/setup_windows.ps1` on the laptop, `scripts/setup_mac.ps1` (run on the laptop) for the Mac. Both use `uv sync --locked`.
- Tests: `uv run pytest -q`
- Generate: `uv run vld generate --n 1000 --workers auto --out $VLD_DATA_DIR/run-<id>`
- Train/evaluate: `uv run vld diagnose --data $VLD_DATA_DIR/run-<id> --out $VLD_RESULTS_DIR/run-<id>`
- Figures: `uv run vld figures --results $VLD_RESULTS_DIR/run-<id>`

## Definition of done (v1)
1. Physics tests pass (see PROMPTS.md Phase 1).
2. 10,000-scenario dataset generated on the Mac, with timing recorded for laptop vs Mac.
3. Rule-based baseline and ML classifier with confusion matrices; ML must beat the baseline on a held-out test set, and the report states where it still fails.
4. Interactive demo: sliders for pump speed, leak rate, outgassing, valve conductance; live pump-down curve and RoR curve; "Diagnose" button.
5. README with the headline plot, one-paragraph physics explanation, results table, and limitations.
