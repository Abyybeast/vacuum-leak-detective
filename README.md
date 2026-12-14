# Vacuum Leak Detective

**When a vacuum chamber pumps down too slowly, what is wrong with it?** A leak, dirty walls, a trapped pocket of air, a tired pump, or a blocked line? This project answers that question with a physics simulator, the rate-of-rise test that equipment engineers use on the fab floor, and a diagnosis model trained on 10,000 simulated chambers.

<table>
<tr>
<td width="58%"><img src="docs/media/headline.png" alt="Pump-down and rate-of-rise curves of a normal chamber and a leaking chamber"></td>
<td width="42%"><img src="docs/media/hero.jpg" alt="Blender render of the vacuum chamber"></td>
</tr>
<tr>
<td><b>Left:</b> the same chamber with and without a 2e-5 Pa·m³/s leak. During pump-down the leak only shows as a higher base pressure (1.3e-6 Torr instead of 2.4e-7 Torr after 30 min). Close the valve, and the leaking chamber's pressure climbs in a straight line, 5.7x faster.</td>
<td><b>Right:</b> the simulated chamber, built as a parametric CAD model whose volume and pump-line size drive the simulator. <a href="docs/media/chamber_drawing.pdf">Technical drawing (PDF)</a> · <a href="docs/media/exploded.mp4">exploded view (video)</a> · <a href="docs/media/turntable.mp4">turntable (video)</a></td>
</tr>
</table>

## Results

- **Diagnosis:** on 2,000 held-out test chambers, a gradient-boosting classifier names the right fault 87.7 % of the time (macro-F1 0.877). A hand-written rule baseline gets 64.1 % (macro-F1 0.619). The hardest class for the model is real_leak (79.0 % recall), usually mistaken for high outgassing or a normal chamber. Details: [diagnosis report](docs/report.md), [confusion matrices](docs/media/confusion.png).
- **Scale:** 10,000 chambers simulated, each with its own size, pumps, lines and gauge error, plus one fault. The Mac mini generates the full dataset in 8.7 s.
- **Two machines, one render:** rendering the same 24 frames took 1428 s on the laptop alone, 979 s on the Mac mini alone and 604 s with both in parallel, a 1.62x speed-up over the faster machine.

## How it works

The chamber is one lumped gas volume. Its pressure follows the throughput balance (O'Hanlon, *A User's Guide to Vacuum Technology*, Ch. 10):

$$V\,\frac{dP}{dt} = Q_\text{out}(t) + Q_\text{leak} + Q_\text{virt}(t) - S_\text{eff}(P)\,\bigl(P - P_\text{ult}\bigr)$$

Gas comes in from the walls (outgassing, decaying as $t^{-\alpha}$), from a real leak (constant), and from a trapped pocket behind a small gap (a virtual leak, which empties over time). The pump takes gas out with an effective speed $S_\text{eff} = S_p C / (S_p + C)$ that the line conductance $C$ limits. A roughing pump works from atmosphere down to 13 Pa, then a turbo pump takes over. After 30 minutes the gate valve closes ($S_\text{eff} = 0$) and the pressure rise is recorded for 300 s. This rate-of-rise curve tells the faults apart: a real leak rises in a straight line with slope $Q_\text{leak}/V$, outgassing rises ever more slowly, and a virtual leak levels off. Each fault class leaves a signature in features of both curves, and the classifier learns them from noisy, gauge-like data.

## How to run

```
uv sync                                                          # Python 3.12 environment
uv run vld generate --n 1000 --workers auto --out data/run-1     # simulate 1000 chambers
uv run vld diagnose --data data/run-1 --out results/run-1        # rule baseline vs ML, report + figures
```

Then open [`demo/index.html`](demo/) in a browser: sliders for pump speed, leak rate, outgassing and line conductance, a live pump-down and rate-of-rise plot, and a **Diagnose** button. More commands (CAD model, technical drawing, Blender renders, the two-machine setup) are in [SETUP.md](SETUP.md), [cad/](cad/) and [render/](render/). Tests: `uv run pytest -q`.

## Limitations and next steps

- **Single fault only.** Every simulated chamber has at most one fault; real chambers can have two at once.
- **Lumped model.** One gas volume, air only, room temperature. No pressure gradients, no gas species, no bake-out.
- **No real sensor data yet.** All curves are simulated. Many parameter ranges (outgassing rates, pump specs) are engineering orders of magnitude, not datasheet values; they are marked TODO in the code. The next step is to validate against logged pump-down data from a real tool.
- **Leaks are the hardest class.** A small leak looks like dirty walls in a 300 s test. A longer test or a helium leak check would separate them.

## Repository

| Folder | Content |
|---|---|
| `src/vld/` | physics core, simulator, fault library, generator, features, diagnosis, plotting, CLI |
| `tests/` | pytest suite: physics sanity checks, conductance coefficients, generator, diagnosis, CAD, render, README numbers |
| `demo/` | static interactive demo with a JavaScript port of the physics (checked against Python within 2 %) |
| `cad/` | FreeCAD build script and TechDraw technical drawing |
| `render/` | Blender scene: hero still, turntable and exploded-view animation |
| `docs/` | one-pager, diagnosis report and the media used in this README (`vld portfolio` writes them from the results) |

Author: Afif Cahya Kautsar (Physics, Universitas Gadjah Mada; Semiconductor Vacuum Process Program, Da-Yeh University).
