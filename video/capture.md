# Captures for the explainer video

## Demo (`use_demo`, 750 frames)

`video/remotion/capture/demo.mjs` drives `demo/index.html` with Playwright (Chromium headless
shell) at 1920x1080, one screenshot per video frame:

1. hold on the healthy default chamber,
2. move the real-leak slider from its default (1e-10) to the case-study leak 2e-5 Pa·m³/s
   (the demo's "Real leak" preset),
3. press **Run rate-of-rise test**,
4. press **Diagnose** (the demo runs the rule baseline only), hold.

The script exits non-zero on any page or console error. Run it against a local server:

```powershell
uv run python -m http.server 8741 --directory demo
cd video/remotion; node capture/demo.mjs http://localhost:8741/index.html $env:VLD_RESULTS_DIR/video/capture/use_demo 750
```

Output: `$VLD_RESULTS_DIR/video/capture/use_demo/frame_NNNN.png` (synced folder, not in git).

## Terminal (`use_terminal`)

`scripts/fresh_clone_check.ps1` saves the real output of `uv sync`, `vld generate`,
`vld diagnose` and `pytest` from a fresh clone to `video/build/terminal/<n>-<step>.txt`
(UTF-8). Remotion's terminal component types these files verbatim; nothing is retyped.
