# Interactive demo

Static web page in the style of a MATLAB figure window: the pump-down curve and the rate-of-rise (RoR) test of one chamber, sliders for the chamber, pumps, lines and faults, and a **Diagnose** button that runs the rule baseline.

Open `index.html` in a browser; no build step and no server are needed. Plotly loads from the CDN. If the CDN cannot be reached, the page falls back to `vendor/plotly.min.js`, a local copy that is not committed (any Plotly 2.x `plotly.min.js` works). To serve the page locally:

```
uv run python -m http.server 8737 --directory demo
```

| File | Content |
|---|---|
| `vld.js` | JS port of the physics core, the curve features and the rule baseline (same equations as `src/vld/`), with a Rosenbrock ROS2 stiff solver |
| `app.js` | sliders, presets and Plotly figures |
| `rules_limits.js`, `golden/*.json` | written by `uv run vld export-demo --results <diagnosis run>`: rule limits learned from the training normals, and five reference scenarios from the Python model |
| `tests/parity.cjs`, `tests/presets.cjs` | Node scripts run by `tests/test_demo.py`: JS vs Python curves (all samples within 2 % in pressure; measured max 0.007 %) and the rule label of each preset |

The demo uses fixed nominal values for what the sliders do not cover: roughing pump ultimate 1 Pa, turbo ultimate 1e-7 Pa, turbo line 100 mm × 0.22 m, crossover at 13 Pa, gate valve closed at 30 min. The spec-normalized features use the healthy chamber's pumps and lines as the design spec, so a weak pump shows up as slower than spec. The ML classifier from the report is not in the page; the rule baseline is.
