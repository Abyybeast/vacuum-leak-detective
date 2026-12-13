"""Phase 1 physics sanity tests (PROMPTS.md Phase 1, tests 1-6, plus coefficient checks)."""

import math

import numpy as np
import pytest

from vld import physics, simulate, units

# --- 6. Units -----------------------------------------------------------------------------

def test_pa_torr_round_trip_is_exact() -> None:
    values = np.logspace(-9, 5.5, 200)
    back = units.torr_to_pa(units.pa_to_torr(values))
    assert np.max(np.abs(back / values - 1)) < 1e-12


def test_one_atmosphere_is_760_torr() -> None:
    assert units.pa_to_torr(units.P_ATM) == pytest.approx(760.0, rel=1e-12)


# --- Conductance coefficients (CLAUDE.md asks to verify 12.1 and 180) ----------------------

def test_molecular_long_tube_matches_12_1_d3_over_L() -> None:
    # d = 1 cm, L = 100 cm, air at 20 C -> 12.1 * 1 / 100 L/s = 0.121 L/s
    c = physics.conductance_molecular_long_tube(d=0.01, length=1.0)
    assert c * 1e3 == pytest.approx(12.1 * 1**3 / 100, rel=0.01)


def test_viscous_tube_matches_180_d4_p_over_L() -> None:
    # d = 1 cm, L = 100 cm, mean pressure 1 Torr -> 180 * 1 * 1 / 100 L/s = 1.8 L/s
    c = physics.conductance_viscous(d=0.01, length=1.0, p_mean=units.torr_to_pa(1.0))
    assert c * 1e3 == pytest.approx(180 * 1**4 * 1 / 100, rel=0.01)


# --- 5. Effective pump speed --------------------------------------------------------------

def test_effective_speed_never_exceeds_pump_or_line() -> None:
    for s_p in np.logspace(-4, 0, 9):
        for c in np.logspace(-5, 1, 13):
            s_eff = physics.effective_speed(s_p, c)
            assert s_eff <= min(s_p, c) * (1 + 1e-12)
            assert s_eff > 0


def test_effective_speed_without_line_is_pump_speed() -> None:
    assert physics.effective_speed(0.25, math.inf) == 0.25


# --- 1. Exponential pump-down -------------------------------------------------------------

def test_constant_speed_pumpdown_is_exponential() -> None:
    v, s, p0 = 0.05, 0.01, 1e5
    chamber = physics.Chamber(volume=v, area=0.0, q1=0.0)
    pump = physics.Pump(speed=s, p_ult=0.0, line=None)
    t = np.linspace(0, 50, 51)
    res = simulate.integrate_stage(chamber, pump, t_span=(0, 50), p0=p0, pt0=p0, t_eval=t)
    expected = p0 * np.exp(-s * t / v)
    assert np.max(np.abs(res.p / expected - 1)) < 0.01


# --- 2. Steady state with constant gas load ----------------------------------------------

def test_steady_state_with_constant_load() -> None:
    q, s_p, p_ult = 1e-4, 0.1, 1e-5
    line = physics.Line(d=0.04, length=0.5)
    chamber = physics.Chamber(volume=0.05, area=0.0, q1=0.0, q_leak=q)
    pump = physics.Pump(speed=s_p, p_ult=p_ult, line=line)
    res = simulate.integrate_stage(chamber, pump, t_span=(0, 3600), p0=1.0, pt0=1.0)
    p_ss = res.p[-1]
    s_eff = physics.effective_speed(s_p, physics.line_conductance(line, p_ss))
    assert p_ss == pytest.approx(p_ult + q / s_eff, rel=0.01)


# --- 3. Rate of rise, real leak only: linear, slope Q/V -----------------------------------

def test_ror_real_leak_is_linear_with_slope_q_over_v() -> None:
    q, v = 2e-6, 0.05
    chamber = physics.Chamber(volume=v, area=0.0, q1=0.0, q_leak=q)
    ror = simulate.rate_of_rise(chamber, t_iso=1800.0, p_start=1e-4, pt_start=1e-4)
    assert len(ror.t) == 301 and ror.t[-1] == pytest.approx(300.0)
    slope, intercept = np.polyfit(ror.t, ror.p, 1)
    assert slope == pytest.approx(q / v, rel=0.01)
    residual = ror.p - (slope * ror.t + intercept)
    assert np.max(np.abs(residual)) < 0.01 * (ror.p[-1] - ror.p[0])


# --- 4. Rate of rise, virtual leak only: levels off at the equilibrium pressure -----------

def test_ror_virtual_leak_levels_off_at_equilibrium() -> None:
    v, v_t, c_v = 0.05, 1e-6, 1e-7  # 1 mL trapped volume, tau = V_t / C_v ~ 10 s
    p_start, pt_start = 1e-4, 10.0
    chamber = physics.Chamber(volume=v, area=0.0, q1=0.0, v_trap=v_t, c_virtual=c_v)
    ror = simulate.rate_of_rise(chamber, t_iso=1800.0, p_start=p_start, pt_start=pt_start)
    # Isothermal gas conservation in the closed system: (V P + V_t P_t) is constant.
    p_eq = (v * p_start + v_t * pt_start) / (v + v_t)
    assert ror.p[-1] == pytest.approx(p_eq, rel=0.01)
    early = ror.p[10] - ror.p[0]
    late = ror.p[-1] - ror.p[-11]
    assert late < 0.01 * early


# --- Two-stage pump-down: plausible for a 50 L chamber ------------------------------------

def test_default_pumpdown_reaches_1e_3_pa_in_minutes() -> None:
    system = simulate.default_system()
    res = simulate.pumpdown(system, t_end=3600.0)
    assert res.t_cross is not None
    t_1e3 = res.time_to(1e-3)
    assert t_1e3 is not None and 60 < t_1e3 < 3600
    assert np.all(np.diff(res.p) <= 1e-12 * res.p[:-1])  # pressure never rises in pump-down


# --- Gauge model --------------------------------------------------------------------------

def test_gauge_noise_is_multiplicative_and_seeded() -> None:
    p = np.full(20000, 1e-3)
    a = simulate.gauge(p, rng=np.random.default_rng(1))
    b = simulate.gauge(p, rng=np.random.default_rng(1))
    assert np.array_equal(a, b)
    assert np.std(np.log(a / p)) == pytest.approx(0.10, rel=0.05)
    assert np.all(a > 0)


def test_gauge_handover_has_no_step() -> None:
    # Pirani reads 20 % high, ion gauge 20 % low; a combination gauge blends them smoothly.
    p = np.logspace(-3, 1, 400)
    r = simulate.gauge(p, rng=np.random.default_rng(0), pirani_noise=0.0, ion_noise=0.0,
                       sig_digits=6, scale_pirani=1.2, scale_ion=0.8)
    ratio = r / p
    assert ratio[0] == pytest.approx(0.8, rel=1e-4) and ratio[-1] == pytest.approx(1.2, rel=1e-4)
    assert np.max(np.abs(np.diff(ratio))) < 0.01
