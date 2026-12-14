# Explainer video: design

Date: 2026-12-14. Status: approved by the author on 2026-12-14.

## Intent

One professional explainer video about Vacuum Leak Detective, for the author's LinkedIn post and the GitHub README. It should tell a recruiter in the first seconds what the project does, and show an equipment engineer that the physics and the tool are real and usable. The author wants a public contribution, so everything the video shows must work for a viewer who clones the repo.

## Goals

- Explain the problem (a chamber that pumps down too slowly) and the five causes the project tells apart: real leak, high outgassing, virtual leak, degraded pump, restriction.
- Show how the project works (gas balance, rate-of-rise test, 10,000 simulated chambers, rule baseline vs ML) and how to use it (browser demo, `vld` commands).
- Walk through one case study, a **real leak**, from symptom to diagnosis to fix, animated in Blender.
- Look professional: clean typography, consistent colours, smooth motion, good audio.

## Non-goals

- No narration or recorded voice. Text on screen, sound effects and music only (it must work muted in the LinkedIn feed).
- No square or vertical cut in this version (16:9 only). A short social cut can come later from the same parts.
- No new physics or features in the Python package. The video shows the project as it is.

## Anti-goals (failure even if the video plays)

- A number on screen that does not come from the code or the results files.
- A step shown in the video that fails for a viewer on a fresh clone.
- Overclaiming: the video must say the data is simulated and that real leaks are the model's weakest class (79.0 % recall).
- Animations that suggest physics the model does not have (for example gas flowing visibly in a lumped single-volume model without saying it is an illustration).
- Audio or footage without a licence that allows reuse.

## Constraints

- All on-screen text in English (project rule). Chat with the author stays in Indonesian.
- Numbers come from `docs/media/numbers.json` (made by `vld portfolio`) or from new results files written by the video scripts; the video's numbers file is checked the same way as the README.
- Pressure shown in Torr; charts in the project's MATLAB look (`vld.plotting`).
- Render budget about 6 h of wall-clock, laptop (RTX 3050, OPTIX) and Mac mini (M6, METAL) in parallel, frame ranges split by measured speed, `--resume`, one file per frame (same rules as `vld render`).
- Ask before adding dependencies. Approved: a separate Node project for Remotion in `video/remotion/`. Remotion's licence is free for individuals; confirm it still applies before publishing.
- Downloading any audio file needs the author's yes per file (filename, source, licence).
- Large outputs (frames, final MP4) go to `$VLD_RESULTS_DIR/video/`, never into git.

## Approaches considered

1. **Blender + matplotlib + ffmpeg.** Simple, no new dependencies, but text motion is basic.
2. **Blender + Remotion.** Professional typography and motion graphics; needs a Node project, and charts would be redrawn in JavaScript.
3. **All in Blender** (scenes, text, VSE editing). One tool, but charts and text are slow and stiff to revise.

**Chosen (by the author): a hybrid of 1 and 2.** Blender renders all 3D scenes; matplotlib renders the animated pressure curves as frame sequences so they are identical to the README and the demo; Remotion composes everything and adds titles, lower-thirds, callouts, transitions and the soundtrack. Reason: the author asked for a professional result for LinkedIn and GitHub, and this keeps every number tied to the Python code.

## Output

- `vacuum-leak-detective-explainer.mp4`: 1920×1080, 30 fps, H.264 + AAC, 3:00–4:00, under 200 MB (LinkedIn limit is 5 GB / 15 min; 1080p is LinkedIn's practical maximum).
- English subtitles file (`.srt`) with the same on-screen text, for accessibility.
- **Hosting (decided by the author): LinkedIn only.** The full MP4 is uploaded to the author's LinkedIn post. The README gets a required 6–10 s silent loop (MP4 under 5 MB in `docs/media/`, plus a GIF fallback if small enough) linking to the LinkedIn post; the link is added after the post exists.
- A credits list (music, sound effects, fonts) in `video/CREDITS.md`.

## Storyboard (target timings)

| # | Section | Time | Content | Source |
|---|---|---|---|---|
| 1 | Hook | 0:00–0:15 | Hero shot of the chamber, a gauge stuck above target. Title: "Your chamber won't pump down. Why?" | Blender |
| 2 | The five causes | 0:15–1:15 | Cut-away chamber. One short beat (~11 s) per cause: gas particles enter through a lid seal (real leak), desorb from the walls (outgassing), escape from a trapped pocket behind a screw (virtual leak), a pump that turns slowly (degraded pump), a pinched pump line (restriction). Each beat ends with its pressure curve next to the normal one. Label: "Illustration" | Blender + matplotlib |
| 3 | How it works | 1:15–1:55 | The gas-balance equation builds up term by term; the rate-of-rise test (valve closes, pressure rises for 300 s, three curve shapes: straight = leak, slowing = outgassing, levelling = virtual leak); 10,000 chambers generated, rules 64.1 % vs ML 87.7 %. | Remotion + matplotlib |
| 4 | How to use it | 1:55–2:45 | Screen capture of the browser demo: move sliders, see the curves, press Diagnose. Then the three `vld` commands in a terminal with their real output. | screen capture + Remotion |
| 5 | Case study: real leak | 2:45–3:30 | "Chamber 7" is slow. RoR is a straight line, 5.7x steeper than normal; slope × V gives the leak rate (2e-5 Pa·m³/s). Diagnosis: real_leak. Blender: helium leak check along the lid flange finds the O-ring leak, the seal is replaced, the RoR is back to normal. Honest note: real leaks are the model's hardest class (79.0 % recall). | Blender + matplotlib + demo |
| 6 | Close | 3:30–3:50 | Turntable and exploded view, the technical drawing, results summary, GitHub link, author name. | existing renders + Remotion |

## Visual style

- Palette from the project: MATLAB blue `#0072BD` for normal, orange `#D95319` for the fault, light grey `#F0F0F0` backgrounds for charts; dark neutral backgrounds for title cards so the steel renders stand out.
- One sans-serif typeface with a free licence (for example Inter, SIL OFL), two weights. Lower-thirds and callouts with short slide/fade motion (200–400 ms, eased).
- Blender: the existing chamber materials and lighting from `render/blender_scene.py`; a cut-away (boolean or clipping) to see inside; gas molecules as small emissive spheres, coloured by source, density illustrative (higher pressure = more particles on a log scale), never claimed to be to scale.
- Charts: `vld.plotting` look, animated by revealing the curve over time; final frame matches the static figure.

## Audio

- One calm, modern instrumental track under the whole video, at low level; short sound effects for valve close, gauge tick, hiss of a leak, helium sniffer beep, transitions.
- Sources: CC0 or CC-BY only (for example Freesound CC0, Pixabay-licensed music if its licence fits LinkedIn reuse, Kevin MacLeod CC-BY). Every file listed in `video/CREDITS.md`.

## Pipeline and files

```
video/
  README.md            how to rebuild the video end to end
  CREDITS.md           music, sound effects, fonts and their licences
  blender/scenes.py    Blender scenes (cut-away, five causes, leak check, fix), run like render/blender_scene.py
  charts/curves.py     simulator -> animated chart frame sequences (PNG) + video_numbers.json
  capture/             scripted screen capture of demo/index.html and of the vld commands
  remotion/            Node project: compositions per section, assembly, subtitles
```

- A `vld video` sub-command (or `scripts/`) drives each stage: `charts`, `blender --scene X --frames A-B`, `capture`, `assemble`. Each stage writes into `$VLD_RESULTS_DIR/video/<stage>/`.
- Blender frames are split laptop/Mac like the final renders: one-frame benchmark per scene first, then choose samples so the whole 3D set finishes in about 6 h.
- Remotion reads frame sequences and clips from the results folder (path from `.env`), renders the final MP4 on the laptop.

## Verification before publishing

- **GitHub (decided by the author): the repo is published later, together with the video.** Until then the closing card's GitHub URL is a placeholder filled from one setting (the author gives the username when publishing), and the final render of the closing card waits for it. Publishing to GitHub needs the author's explicit go-ahead at that time.
- Fresh-clone check, twice: now from a local clone (`git clone` of this repo into a temporary folder), and again from the public GitHub repo right before the LinkedIn post. Each time: `uv sync`, run the three commands shown in section 4 and open the demo; they must work exactly as shown.
- Every number on screen comes from `numbers.json` or `video_numbers.json`; a test checks the subtitle file against them.
- Watch the full video at 1080p muted and with sound; check text is readable on a phone.

## Calls made after the builder check

These were settled by Claude, not decided by the author; the author can overrule any of them.

- **Commands in section 4:** `uv sync`, `uv run vld generate --n 1000 ...` and `uv run vld diagnose ...`, as in the README. The capture shows their real output, labelled on screen "small demo run (1,000 chambers)". Its numbers go into `video_numbers.json`, so they are allowed on screen and checked like the others; the headline 10k numbers stay in section 3 and are labelled "full dataset (10,000 chambers)".
- **Video-only props:** the turbo pump, roughing line, O-ring, the screw with its trapped pocket and the helium leak detector with its sniffer probe are modelled only in `video/blender/` (not in `ChamberGeometry` or the CAD pipeline), simple and procedural, in the same materials. They are part of the "Illustration" label of section 2 and 5.
- **Case-study diagnosis:** the builder simulates the case-study chamber with gauge noise (as in the dataset) and runs both the rule baseline and the saved ML model (`full-10k/model.joblib`) on it, writing both labels and the ML probability to `video_numbers.json`. The video shows the ML result and the rule result side by side. If the ML model does not say real_leak for 2e-5 Pa·m³/s, the builder picks another leak rate inside the real_leak class range that it does classify correctly, says so in the spec, and keeps the 79.0 % recall note on screen so the case is not presented as typical.
- **Demo screen capture** shows the rule baseline (the only classifier in the page) and says so in a callout.

## Left to the builder

- Exact Blender technique for the cut-away and particles (geometry nodes or particle system).
- Scene lengths within the storyboard ranges.
- Remotion composition structure and transition style, within the visual style above.
- Choice of the specific music and sound effects (each download approved by the author).
