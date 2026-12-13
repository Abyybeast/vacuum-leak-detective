# CAD: parametric chamber (FreeCAD)

All dimensions come from `vld.chamber.ChamberGeometry` (mm). `geometry.json` is written from it; nothing here defines a dimension.

```
uv run vld cad                                  # defaults -> cad/geometry.json -> cad/out/
uv run vld cad --geometry my_chamber.json       # build from an edited JSON
uv run vld plot-pumpdown --geometry my_chamber.json   # same JSON drives the simulator
```

`vld cad` runs `build_chamber.py` with FreeCADCmd (`VLD_FREECADCMD` in `.env`, about 5 s) and prints the cavity volume three ways: analytical (cylinder plus port stubs, `chamber.py`), FreeCAD shape, and `cavity.stl` (trimesh, `uv sync --group cad`). Default chamber: 50.748 L analytical, +0.0001 % shape, −0.016 % STL.

Output in `cad/out/` (not committed): `chamber.FCStd`, `chamber.step` (named parts), `chamber.stl`, `cavity.stl`, `parts/<name>.stl`, `report.json`.

| Part | What it is |
|---|---|
| `body` | Ø400 × 400 mm inner cylinder, 3 mm wall, 12 mm bottom plate, port bores |
| `lid_flange`, `lid` | ISO-K DN400 flange ring (OD 440 mm) and a flat 20 mm lid |
| `pump_port` | DN100 ISO-K stub on +x (Ø97.6 mm bore, flange OD 130 mm) |
| `gate_valve`, `pump_pipe` | gate valve body (80 mm face to face) and spool towards the turbo pump |
| `gauge_port`, `gauge` | DN25 ISO-KF stub on −y (flange OD 40 mm) and the combination gauge head |
| `feet` | three feet under the bottom plate |

The turbo line used by the simulator is pump port + gate valve + spool (Ø97.6 mm × 200 mm). The roughing line is an external KF25 hose and is not drawn. Dimensions marked TODO in `chamber.py` (wall and plate thicknesses, gate valve body, KF25 bore, gauge head) are not verified against a standard or datasheet.

`snapshot_view.py` (FreeCAD GUI mode: `& $env:VLD_FREECAD_GUI cad\snapshot_view.py`) imports `chamber.step`, lists its parts in `out/step_parts.txt`, saves `out/freecad_view.png` and closes FreeCAD.

## Technical drawing (TechDraw, laptop only)

```
uv run vld cad        # first: writes cad/out/chamber.FCStd
uv run vld drawing    # opens the FreeCAD GUI for about 20 s, then closes it
```

`make_drawing.py` builds an A3 landscape sheet on the ISO 5457 template (first-angle projection symbol and ISO 7200 title block are part of the template) and exports `out/chamber_drawing.pdf`, `out/chamber_drawing.svg` and `out/drawing_report.json`. TechDraw exports pages only from the GUI, so `FreeCADCmd` cannot do this step; `VLD_FREECAD_GUI` in `.env` points to `freecad.exe`.

Sheet content, scale 1:10 (ISO 5455):

- Projection group (first angle): front view, right side view on its left, top view below it. Section lines A-A (top view) and B-B (front view).
- Section A-A through the pump-port axis, section B-B through the gauge-port axis, detail C (1:2) of the gauge port, isometric view.
- Ten dimensions, each attached to model vertices and checked against `geometry.json` in `drawing_report.json` (the run fails on a mismatch): inner diameter, inner height, wall thickness, overall height, lid flange OD, pump-port bore, pump flange OD, pump-line length, gauge-port bore, gauge flange OD.
- Centre lines on the chamber and port axes, item balloons 1-9 and a parts list (item, name, nominal size or standard, quantity).
- Title block (author, date, scale, units, projection, drawing number VLD-CH-001) and notes, including "Nominal dimensions of a simulation model. Not for manufacture."

If the GUI cannot be started from the command line: open FreeCAD, then Macro > Macros..., select `cad/make_drawing.py` and Execute. It reads `cad/out/chamber.FCStd` and `cad/geometry.json` by default, writes the same files and closes FreeCAD when done; `out/drawing_log.txt` ends with `VLD_DRAWING_OK` on success.
