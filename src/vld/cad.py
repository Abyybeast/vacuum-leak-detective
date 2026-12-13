"""Run the FreeCAD model build (cad/build_chamber.py), cross-check the cavity volume, and make
the TechDraw drawing (cad/make_drawing.py).

FreeCAD is an external program, found through VLD_FREECADCMD (headless build) and
VLD_FREECAD_GUI (drawing: TechDraw exports pages only from the GUI) in .env. FreeCAD's own
output is captured and shown only when a step fails.
"""

import json
import os
import subprocess
from pathlib import Path

from vld.chamber import ChamberGeometry

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "cad" / "build_chamber.py"
DRAWING_SCRIPT = ROOT / "cad" / "make_drawing.py"
DEFAULT_GEOMETRY = ROOT / "cad" / "geometry.json"
DEFAULT_OUT = ROOT / "cad" / "out"


class CadError(RuntimeError):
    """FreeCAD is missing or the build script failed."""


def _tool(var: str, what: str) -> Path:
    value = os.environ.get(var)
    if not value:
        raise CadError(f"{var} is not set. Install FreeCAD and put the full path of {what} "
                       "in .env; see SETUP.md.")
    path = Path(value)
    if not path.is_file():
        raise CadError(f"{var} points to {path}, which does not exist. "
                       "Check the FreeCAD install path in .env.")
    return path


def freecadcmd() -> Path:
    """Path of FreeCADCmd from VLD_FREECADCMD; CadError with a clear message if unusable."""
    return _tool("VLD_FREECADCMD", "FreeCADCmd (freecadcmd.exe on Windows)")


def freecad_gui() -> Path:
    """Path of the FreeCAD GUI from VLD_FREECAD_GUI (needed for the TechDraw export)."""
    return _tool("VLD_FREECAD_GUI", "the FreeCAD GUI (freecad.exe on Windows)")


def build(geometry: str | Path, out: str | Path, timeout: float = 600) -> dict:
    """Build the model from a geometry JSON into `out`; returns FreeCAD's report.json."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "VLD_CAD_GEOMETRY": str(Path(geometry).resolve()),
           "VLD_CAD_OUT": str(out.resolve())}
    proc = subprocess.run([str(freecadcmd()), str(SCRIPT)], env=env, capture_output=True,
                          check=False, text=True, errors="replace", timeout=timeout)
    log = (proc.stdout or "") + (proc.stderr or "")
    (out / "freecad_log.txt").write_text(log, encoding="utf-8")
    if proc.returncode != 0 or "VLD_CAD_OK" not in log:
        tail = "\n".join(line for line in log.splitlines() if "%)" not in line)[-2000:]
        raise CadError(f"FreeCAD build failed (exit {proc.returncode}). Log tail:\n{tail}")
    return json.loads((out / "report.json").read_text(encoding="utf-8"))


def drawing(geometry: str | Path = DEFAULT_GEOMETRY, out: str | Path = DEFAULT_OUT,
            timeout: float = 300) -> dict:
    """Make chamber_drawing.pdf/.svg from out/chamber.FCStd in the FreeCAD GUI.

    FreeCAD opens a window for about 20 s and closes itself. Returns drawing_report.json
    (dimensions measured on the model, parts list, title block)."""
    out = Path(out)
    exe = freecad_gui()
    if not (out / "chamber.FCStd").is_file():
        raise CadError(f"{out / 'chamber.FCStd'} not found: run `vld cad` first.")
    log_path = out / "drawing_log.txt"
    log_path.unlink(missing_ok=True)
    env = {**os.environ, "VLD_DRAWING_GEOMETRY": str(Path(geometry).resolve()),
           "VLD_DRAWING_OUT": str(out.resolve())}
    proc = subprocess.run([str(exe), str(DRAWING_SCRIPT)], env=env, capture_output=True,
                          check=False, text=True, errors="replace", timeout=timeout)
    log = log_path.read_text(encoding="utf-8") if log_path.is_file() else ""
    if "VLD_DRAWING_OK" not in log:
        tail = (log or (proc.stdout or "") + (proc.stderr or ""))[-2000:]
        raise CadError(f"FreeCAD drawing failed (exit {proc.returncode}). Log tail:\n{tail}\n"
                       "If the GUI cannot start, open cad/out/chamber.FCStd in FreeCAD and run "
                       "cad/make_drawing.py from Macro > Macros (see cad/README.md).")
    return json.loads((out / "drawing_report.json").read_text(encoding="utf-8"))


def publish_parts(out: str | Path, results: str | Path) -> Path:
    """Copy out/parts/*.stl to results/cad/parts (the synced folder), so the Mac mini can
    render without FreeCAD. Returns the destination folder."""
    import shutil

    dest = Path(results) / "cad" / "parts"
    dest.mkdir(parents=True, exist_ok=True)
    for stl in sorted((Path(out) / "parts").glob("*.stl")):
        shutil.copy2(stl, dest / stl.name)
    return dest


def stl_volume_mm3(path: str | Path) -> float:
    """Enclosed volume of an STL mesh [mm^3]; needs the optional `cad` group (trimesh)."""
    import trimesh

    mesh = trimesh.load(str(path), force="mesh")
    if not mesh.is_watertight:
        raise CadError(f"{path} is not watertight, its volume is meaningless")
    return float(mesh.volume)


def run(geometry: ChamberGeometry, geometry_path: str | Path = DEFAULT_GEOMETRY,
        out: str | Path = DEFAULT_OUT) -> dict:
    """Save geometry.json, build the model, and compare the three cavity volumes."""
    geometry.save(geometry_path)
    report = build(geometry_path, out)
    analytic = geometry.inner_volume() * 1e9  # m^3 -> mm^3
    shape = report["cavity_volume_mm3"]
    try:
        stl = stl_volume_mm3(Path(out) / "cavity.stl")
    except ImportError:
        stl = None
    return {
        "analytic_mm3": analytic,
        "shape_mm3": shape,
        "stl_mm3": stl,
        "shape_rel_error": shape / analytic - 1,
        "stl_rel_error": None if stl is None else stl / analytic - 1,
        "report": report,
        "out": Path(out),
    }
