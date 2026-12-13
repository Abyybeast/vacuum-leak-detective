"""Phase 4b: ChamberGeometry is the single source of the chamber dimensions."""

import math
from dataclasses import replace

import numpy as np
import pytest

from vld import chamber, simulate
from vld.chamber import ChamberGeometry


def test_default_chamber_is_about_50_litres() -> None:
    g = ChamberGeometry()
    cylinder = math.pi / 4 * 0.400**2 * 0.400
    assert g.inner_volume() == pytest.approx(cylinder, rel=0.02)
    assert g.inner_volume() > cylinder  # the port stubs add volume


def test_port_stub_volume_matches_monte_carlo() -> None:
    # Volume of the pump-port stub outside the main cylinder, checked by sampling points.
    g = ChamberGeometry()
    R = g.inner_diameter / 2
    r = g.pump_port_d / 2
    x_end = R + g.pump_port_length
    rng = np.random.default_rng(0)
    n = 400_000
    x = rng.uniform(R - r, x_end, n)
    y = rng.uniform(-r, r, n)
    z = rng.uniform(-r, r, n)
    inside = (y**2 + z**2 < r**2) & (x**2 + y**2 > R**2)
    mc_mm3 = inside.mean() * (x_end - (R - r)) * (2 * r) ** 2
    assert chamber.stub_volume_mm3(R, r, g.pump_port_length) == pytest.approx(mc_mm3, rel=0.01)


def test_si_conversion_happens_here() -> None:
    g = ChamberGeometry()
    d, length = g.pump_line()
    assert d == pytest.approx(g.pump_port_d / 1000)
    assert length == pytest.approx(
        (g.pump_port_length + g.gate_valve_length + g.pump_pipe_length) / 1000
    )
    assert g.rough_line() == pytest.approx((g.rough_line_d / 1000, g.rough_line_length / 1000))
    assert 0.6 < g.wall_area() < 1.0  # m^2, cylinder + bottom + lid + stubs


def test_json_round_trip(tmp_path) -> None:
    g = replace(ChamberGeometry(), inner_diameter=450.0)
    path = tmp_path / "geometry.json"
    g.save(path)
    assert ChamberGeometry.load(path) == g
    assert path.read_text(encoding="utf-8").count("inner_diameter") == 1


def test_simulator_takes_geometry_from_chamber() -> None:
    g = ChamberGeometry()
    system = simulate.default_system(g)
    assert system.chamber.volume == pytest.approx(g.inner_volume())
    assert system.chamber.area == pytest.approx(g.wall_area())
    assert (system.turbo.line.d, system.turbo.line.length) == pytest.approx(g.pump_line())
    assert (system.rough.line.d, system.rough.line.length) == pytest.approx(g.rough_line())


def _time_to(g: ChamberGeometry, p: float) -> float:
    return simulate.pumpdown(simulate.default_system(g), t_end=3600.0).time_to(p)


def test_larger_chamber_diameter_pumps_down_slower() -> None:
    g = ChamberGeometry()
    big = replace(g, inner_diameter=500.0)
    assert _time_to(big, 13.0) > 1.2 * _time_to(g, 13.0)


def test_narrower_pump_line_pumps_down_slower() -> None:
    g = ChamberGeometry()
    narrow = replace(g, pump_port_d=40.0)
    assert _time_to(narrow, 1e-3) > 1.05 * _time_to(g, 1e-3)
