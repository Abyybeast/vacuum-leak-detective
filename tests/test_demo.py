"""Phase 4: golden curves for the web demo and JS vs Python parity."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from vld import export_demo, faults

ROOT = Path(__file__).resolve().parents[1]
LIMITS = {"log_gas_load_per_area": -5.0, "t_13Pa_norm": 12.0, "t_1kPa_norm": 6.0,
          "log_speed_ratio": -0.2}


def test_export_writes_golden_curves_and_rules(tmp_path) -> None:
    export_demo.export(tmp_path, LIMITS)
    files = sorted(p.name for p in (tmp_path / "golden").glob("*.json"))
    assert len(files) == 5
    g = json.loads((tmp_path / "golden" / files[0]).read_text(encoding="utf-8"))
    for key in ("params", "pd_t", "pd_p", "ror_t", "ror_p", "features", "rules_label"):
        assert key in g
    assert g["rules_label"] in faults.FAULTS
    rules_js = (tmp_path / "rules_limits.js").read_text(encoding="utf-8")
    assert "VLD_RULE_LIMITS" in rules_js and "log_speed_ratio" in rules_js


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_js_model_matches_python_golden_curves() -> None:
    out = subprocess.run(
        ["node", str(ROOT / "demo" / "tests" / "parity.cjs"), str(ROOT / "demo" / "golden")],
        capture_output=True, text=True, check=True,
    )
    results = json.loads(out.stdout)
    assert len(results) == 5
    for r in results:
        # Within 2 % in pressure, i.e. |ln P_js - ln P_py| < 0.02, on every sample.
        assert r["max_dlnp_pumpdown"] < 0.02, r
        assert r["max_dlnp_ror"] < 0.02, r
        assert r["js_label"] == r["py_label"], r


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_demo_presets_get_their_rule_label() -> None:
    out = subprocess.run(["node", str(ROOT / "demo" / "tests" / "presets.cjs")],
                         capture_output=True, text=True, check=True)
    labels = {name: r["label"] for name, r in json.loads(out.stdout).items()}
    assert labels == {
        "Healthy chamber": "normal",
        "Real leak": "real_leak",
        "Virtual leak (trapped volume)": "virtual_leak",
        "High outgassing (wet chamber)": "high_outgassing",
        "Weak roughing pump": "degraded_pump",
        "Restricted roughing line": "restriction",
        "Weak turbo pump": "degraded_pump",
    }


def test_export_writes_geometry_js(tmp_path) -> None:
    export_demo.export(tmp_path, LIMITS)
    text = (tmp_path / "geometry.js").read_text(encoding="utf-8")
    assert "VLD_GEOMETRY" in text and '"inner_diameter": 400.0' in text


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_js_chamber_volume_matches_python() -> None:
    from dataclasses import replace

    from vld.chamber import ChamberGeometry

    cases = [{}, {"inner_diameter": 300.0}, {"inner_height": 650.0, "pump_port_d": 40.0},
             {"inner_diameter": 600.0, "pump_port_d": 150.0}]
    out = subprocess.run(["node", str(ROOT / "demo" / "tests" / "geometry.cjs"),
                          json.dumps(cases)], capture_output=True, text=True, check=True)
    for case, js in zip(cases, json.loads(out.stdout), strict=True):
        g = replace(ChamberGeometry(), **case)
        assert js["volume"] == pytest.approx(g.inner_volume(), rel=0.005), case
        assert js["area"] == pytest.approx(g.wall_area(), rel=1e-6), case
        assert js["pump_line"] == pytest.approx(list(g.pump_line()), rel=1e-9), case
