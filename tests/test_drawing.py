"""Phase 4c: TechDraw drawing. The full run needs the FreeCAD GUI and is skipped without it."""

import json
import os
from pathlib import Path

import pytest

from vld import cad
from vld.chamber import ChamberGeometry

if not Path(os.environ.get("VLD_FREECAD_GUI", "missing")).is_file():
    from dotenv import find_dotenv, load_dotenv

    load_dotenv(find_dotenv(usecwd=True))
HAS_GUI = Path(os.environ.get("VLD_FREECAD_GUI", "missing")).is_file()
HAS_CMD = Path(os.environ.get("VLD_FREECADCMD", "missing")).is_file()


def test_gui_path_must_be_set(monkeypatch) -> None:
    monkeypatch.delenv("VLD_FREECAD_GUI", raising=False)
    with pytest.raises(cad.CadError, match="VLD_FREECAD_GUI"):
        cad.freecad_gui()


def test_drawing_needs_the_model_first(tmp_path, monkeypatch) -> None:
    exe = tmp_path / "freecad.exe"
    exe.write_bytes(b"")
    monkeypatch.setenv("VLD_FREECAD_GUI", str(exe))
    with pytest.raises(cad.CadError, match="vld cad"):
        cad.drawing(tmp_path / "geometry.json", tmp_path / "out")


@pytest.mark.skipif(not (HAS_GUI and HAS_CMD), reason="FreeCAD GUI not installed (laptop only)")
def test_drawing_pdf_svg_and_dimensions(tmp_path) -> None:
    g = ChamberGeometry()
    geometry = tmp_path / "geometry.json"
    out = tmp_path / "out"
    g.save(geometry)
    cad.build(geometry, out)
    report = cad.drawing(geometry, out)

    assert (out / "chamber_drawing.pdf").stat().st_size > 20_000
    svg = (out / "chamber_drawing.svg").read_text(encoding="utf-8", errors="replace")
    assert "VLD-CH-001" in svg
    dims = {d["name"]: d for d in report["dimensions"]}
    expected = {
        "D_inner": g.inner_diameter, "D_height": g.inner_height, "D_wall": g.wall_thickness,
        "D_pump_port": g.pump_port_d, "D_gauge_port": g.gauge_port_d,
        "D_lid_flange": g.lid_flange_od, "D_pump_flange": g.pump_flange_od,
        "D_gauge_flange": g.gauge_flange_od, "D_pump_line": g.pump_line()[1] * 1000,
        "D_overall": g.lid_thickness + g.inner_height + g.bottom_thickness + g.foot_height,
    }
    assert set(dims) == set(expected)
    for name, value in expected.items():
        assert dims[name]["measured_mm"] == pytest.approx(value, abs=0.01), name
    assert len(report["parts_list"]) == 9
    title = report["title_block"]
    assert title["creator"] == "Afif Cahya Kautsar"
    assert title["scale"] == "1 : 10"
    assert json.dumps(report["notes"]).count("Not for manufacture") == 1
