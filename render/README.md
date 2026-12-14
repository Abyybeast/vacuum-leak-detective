# Render: Blender scene of the chamber

`blender_scene.py` builds the scene from the part STL files of `vld cad` (`cad/out/parts/`) and renders with Cycles. Normally run through the wrapper, which times every frame:

```
uv run vld render --mode hero                         # 3840x2160 still, 256 samples
uv run vld render --mode turntable --frames 1-60      # 1920x1080, 120 frames, 96 samples
uv run vld render --mode exploded --log-benchmark     # append a row to handoff/machines.md
uv run vld render --mode hero --camera side --percent 25 --samples 32   # quick look
```

Output: `$VLD_RESULTS_DIR/renders/<mode>/` (`hero_<camera>.png`, or `frame_0001.png` ... one file per frame, written to a hidden temporary name first so Syncthing never copies a half-written frame). The Cycles device comes from `--device` or `VLD_CYCLES_DEVICE` (OPTIX on the laptop, METAL on the Mac mini, CPU anywhere).

Scene:

- Materials by part name, all procedural: brushed stainless steel (body, lid, flanges, ports, spool; anisotropic, radial tangent, noise streaks), dark anodised aluminium (gate valve), matte black (gauge head), rubber (feet). A 1.5 mm Bevel modifier rounds the sharp CAD edges so the lid and flanges read as separate parts (the Cycles Bevel shader node gave the same look at 30x the render time).
- Light grey gradient background for the camera, dark studio for reflections, four strip and box area lights, and a floor disc that fades into the horizon colour.
- Turntable: the chamber turns once around its axis in 120 frames (30 fps, 4 s); the lights stay fixed. Frame 121 would equal frame 1, so the video loops.
- Exploded: frames 1-40 the body lifts off its feet and the other parts move apart along their axes (eased), 41-80 hold, 81-120 reassemble.

Laptop timings (RTX 3050 Laptop, OPTIX, 2026-12-14): hero 4K 140 s; turntable 17 s per frame and exploded 19 s per frame at 1080p. The first frame of a run is slower because of the GPU kernel compile; `vld render` leaves it out of sec/frame.

Final videos (2026-12-14): `--resolution 2560x1440 --samples 256 --length 360` for both modes (360 frames, 12 s at 30 fps), split between the two machines by speed with `--frames` ranges and `--resume`:

| machine | device | sec/frame at 1440p, 256 samples | frames rendered |
|---|---|---|---|
| laptop (RTX 3050 Laptop) | OPTIX | 52.7-58.1 | 436 (turntable 1-140, exploded 1-296) |
| Mac mini (Apple M6, 12-core GPU) | METAL | 38.5-43.8 | 284 (turntable 141-360, exploded 297-360) |

The laptop rendered for 6.6 h. The Mac joined after 3.6 h (it was held up by macOS Setup Assistant after an update) and rendered for 3.4 h; the whole run took about 7 h. For comparison, the laptop alone would need about 11 h, and both machines from the start about 4.7 h. The Mac is about 1.4x faster per frame. Per-run rows are in `handoff/machines.md`. Keep the laptop on mains power and stop it from sleeping during a long render: a Modern Standby pause stretched one frame to 7.8 h.

Encode (after all frames are present):

```
ffmpeg -framerate 30 -i frame_%04d.png -c:v libx264 -crf 20 -preset veryfast -pix_fmt yuv420p turntable.mp4
```
