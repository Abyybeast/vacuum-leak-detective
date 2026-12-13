"""Fault library (six classes) and log-uniform parameter sampling.

Every scenario is one chamber with chamber-to-chamber variation (size, wall area, pumps,
lines, outgassing, gauge calibration) plus at most one fault. Ranges overlap on purpose so
the classes are not trivially separable.

All ranges below are engineering orders of magnitude chosen for a 20-100 L high-vacuum
chamber, not values from a cited table. TODO (flagged to the user): check them against real
equipment data before quoting results.
"""

import math

import numpy as np

from vld import physics
from vld.simulate import System

FAULTS = ["normal", "real_leak", "high_outgassing", "virtual_leak", "degraded_pump", "restriction"]

T_ISO = 1800.0  # pump-down time before the rate-of-rise test [s]


def log_uniform(rng: np.random.Generator, low: float, high: float) -> float:
    """A value whose logarithm is uniform between log(low) and log(high)."""
    return float(math.exp(rng.uniform(math.log(low), math.log(high))))


def sample_params(rng: np.random.Generator, label: str) -> dict:
    """Draw one scenario's parameters (flat dict of numbers plus 'label')."""
    if label not in FAULTS:
        raise ValueError(f"unknown fault class {label!r}")
    volume = log_uniform(rng, 0.02, 0.10)  # 20-100 L
    p = {
        "label": label,
        "volume": volume,
        # Cube wall area times 1.0-1.5 for fixtures and ports.
        "area": 6 * volume ** (2 / 3) * float(rng.uniform(1.0, 1.5)),
        "q1": log_uniform(rng, 1e-6, 5e-6),  # Pa m/s after 1 h, clean unbaked steel
        "alpha": float(rng.uniform(0.9, 1.1)),
        "q_leak": log_uniform(rng, 1e-11, 1e-9),  # background leak of a tight chamber
        "v_trap": 0.0,
        "c_virtual": 0.0,
        "rough_speed": log_uniform(rng, 6.0, 12.0) / 3600,  # 6-12 m^3/h
        "rough_p_ult": log_uniform(rng, 0.5, 2.0),
        "rough_d": float(rng.uniform(0.020, 0.030)),  # KF25-ish hose
        "rough_L": float(rng.uniform(0.5, 2.0)),
        "turbo_speed": log_uniform(rng, 0.2, 0.3),  # 200-300 L/s
        "turbo_p_ult": log_uniform(rng, 5e-8, 2e-7),
        "turbo_d": 0.10,
        "turbo_L": float(rng.uniform(0.15, 0.30)),
        "p_cross": 13.0,
        "speed_factor": 1.0,
        "conductance_factor": 1.0,
        "fault_stage": -1,  # 0 roughing, 1 turbo, -1 no pump/line fault
        # Gauge: per-scenario calibration error (systematic) + sample-to-sample noise.
        "gauge_scale_pirani": float(np.exp(0.10 * rng.standard_normal())),
        "gauge_scale_ion": float(np.exp(0.10 * rng.standard_normal())),
        "gauge_noise": 0.02,
        "t_iso": T_ISO,
    }
    if label == "real_leak":
        p["q_leak"] = log_uniform(rng, 5e-7, 5e-5)
    elif label == "high_outgassing":
        p["q1"] *= log_uniform(rng, 3.0, 30.0)
        p["alpha"] = float(rng.uniform(0.5, 1.0))  # water-dominated, slower decay
    elif label == "virtual_leak":
        # In this linear model the trapped volume empties with tau = V_t / C_v, and the RoR
        # levels off with (almost) the same tau. To be visible at t_iso and level off within
        # the 300 s test, tau must be a few hundred seconds.
        p["v_trap"] = log_uniform(rng, 1e-6, 2e-5)  # 1-20 mL
        p["c_virtual"] = p["v_trap"] / log_uniform(rng, 200.0, 700.0)
    elif label == "degraded_pump":
        p["speed_factor"] = float(rng.uniform(0.2, 0.7))
        p["fault_stage"] = int(rng.integers(0, 2))
    elif label == "restriction":
        p["conductance_factor"] = float(rng.uniform(0.05, 0.3))
        p["fault_stage"] = int(rng.integers(0, 2))
    return p


def build_system(p: dict) -> System:
    """Turn a parameter dict into a simulate.System, applying the fault to its stage."""
    speed = [p["rough_speed"], p["turbo_speed"]]
    scale = [1.0, 1.0]
    if p["fault_stage"] in (0, 1):
        speed[p["fault_stage"]] *= p["speed_factor"]
        scale[p["fault_stage"]] *= p["conductance_factor"]
    chamber = physics.Chamber(
        volume=p["volume"], area=p["area"], q1=p["q1"], alpha=p["alpha"],
        q_leak=p["q_leak"], v_trap=p["v_trap"], c_virtual=p["c_virtual"],
    )
    rough = physics.Pump(
        speed=speed[0], p_ult=p["rough_p_ult"],
        line=physics.Line(d=p["rough_d"], length=p["rough_L"], scale=scale[0]),
    )
    turbo = physics.Pump(
        speed=speed[1], p_ult=p["turbo_p_ult"],
        line=physics.Line(d=p["turbo_d"], length=p["turbo_L"], scale=scale[1]),
    )
    return System(chamber=chamber, rough=rough, turbo=turbo, p_cross=p["p_cross"])
