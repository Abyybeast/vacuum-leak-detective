# Explainer video

A ~3:50 explainer (1920×1080, 30 fps, no narration: on-screen text, sound effects, music) for
LinkedIn and GitHub, plus a short muted loop for the README. Every number on screen comes from
the results files (`docs/media/numbers.json`, `video/build/video_numbers.json`).

| Part | Made with | Where it lives |
|---|---|---|
| Timeline (scenes, frame counts) | `video/timeline.json` | git |
| On-screen text | `video/script.json` → `vld video captions` → `video/build/captions.json`, `explainer.srt` | git / build |
| Case-study numbers | `vld video numbers` → `video/build/video_numbers.json` | build |
| Animated charts | `vld video charts` (matplotlib) | `$VLD_RESULTS_DIR/video/charts/<scene>/` |
| 3D scenes | `vld video blender --scene X --frames A-B` (Blender, `video/blender/`) | `$VLD_RESULTS_DIR/video/blender/<scene>/` |
| Demo screen capture | `video/remotion/capture/demo.mjs` (Playwright), see `capture.md` | `$VLD_RESULTS_DIR/video/capture/use_demo/` |
| Terminal output | `scripts/fresh_clone_check.ps1` | `video/build/terminal/` |
| Audio | `video/audio.json`, credits in `CREDITS.md` | `$VLD_RESULTS_DIR/video/audio/` |
| Assembly | Remotion project in `video/remotion/` | output MP4 in `$VLD_RESULTS_DIR/video/` |

Frame folders are written one PNG per frame, so the laptop and the Mac mini can render
different frame ranges of the same scene into the synced folder (split by measured
sec/frame; see the `Benchmarks` table in `handoff/machines.md`).

## Build order

```powershell
uv run vld video numbers
uv run vld video captions
uv run vld video charts
uv run vld video blender --scene hook_gauge --frames 1-450 --samples 128 --resume   # per scene, per machine
uv run vld video check          # every frame present, none empty, no Syncthing conflicts
cd video/remotion
npm ci
npm test                        # timeline and cue checks
npm run render                  # runs vld video check again, then renders the MP4
npm run loop                    # docs/media/explainer_loop.mp4, < 5 MB
```

`npm run prep` (also run by `npm run dev`) links `public/video` → `$VLD_RESULTS_DIR/video` and
`public/media` → `docs/media` and gathers the JSON inputs into `src/generated/data.json`.
`npm run dev` opens Remotion Studio; scenes whose frames are not rendered yet show a
placeholder there, and `npm run render` refuses to start until `vld video check` passes.
`npm run still -- <scene> ...` writes one still per scene to `$VLD_RESULTS_DIR/video/stills/`.

## Licences

Remotion is free for individuals and companies of up to three people (remotion.dev/license).
Font: Inter (SIL OFL 1.1). Audio: see `CREDITS.md`; the two CC BY tracks need the attribution
lines from there in the video description.
