"""Phase 4b: the FreeCAD model matches ChamberGeometry. Skipped without FreeCAD or trimesh."""

import os
from dataclasses import replace
from pathlib import Path

import pytest

from vld import cad
from vld.chamber import ChamberGeometry

pytest.importorskip("trimesh")
if not Path(os.environ.get("VLD_FREECADCMD", "missing")).is_file():
    from dotenv import find_dotenv, load_dotenv

    load_dotenv(find_dotenv(usecwd=True))
pytestmark = pytest.mark.skipif(
    not Path(os.environ.get("VLD_FREECADCMD", "missing")).is_file(),
    reason="FreeCAD not installed (VLD_FREECADCMD)",
)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("cad")
    return cad.run(ChamberGeometry(), tmp / "geometry.json", tmp / "out")


def test_exports_all_files(built) -> None:
    out = built["out"]
    for name in ("chamber.FCStd", "chamber.step", "chamber.stl", "cavity.stl"):
        assert (out / name).stat().st_size > 1000, name
    parts = sorted(p.stem for p in (out / "parts").glob("*.stl"))
    assert parts == sorted(["body", "lid", "lid_flange", "pump_port", "pump_pipe", "gate_valve",
                            "gauge_port", "gauge", "feet"])
    assert all(p["valid"] for p in built["report"]["parts"].values())


def test_step_contains_named_parts(built) -> None:
    step = (built["out"] / "chamber.step").read_text(encoding="utf-8", errors="replace")
    for name in ("body", "lid_flange", "gate_valve", "gauge_port", "feet"):
        assert f"'{name}'" in step, name


def test_cavity_volume_matches_analytic(built) -> None:
    assert abs(built["shape_rel_error"]) < 0.005  # FreeCAD shape within 0.5 %
    assert abs(built["stl_rel_error"]) < 0.02  # cavity.stl within 2 %


def test_diameter_change_reaches_the_model(tmp_path) -> None:
    g = replace(ChamberGeometry(), inner_diameter=300.0)
    res = cad.run(g, tmp_path / "geometry.json", tmp_path / "out")
    bbox = res["report"]["bounding_box_mm"]
    assert bbox[1] == pytest.approx(-(150 + g.gauge_port_length + g.gauge_length), abs=0.1)
    assert abs(res["shape_rel_error"]) < 0.005


def test_missing_freecad_gives_clear_error(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("VLD_FREECADCMD", str(tmp_path / "nope.exe"))
    with pytest.raises(cad.CadError, match="does not exist"):
        cad.run(ChamberGeometry(), tmp_path / "g.json", tmp_path / "out")
