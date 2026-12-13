"""Curve features extracted from measured pump-down and rate-of-rise curves.

Only the gauge readings are used (never the simulation parameters), so the same code would
run on real logged data. One line per feature:

- t_1kPa:          time to reach 1e3 Pa [s]; early roughing speed (pump speed, not the line).
- t_13Pa:          time to reach the 13 Pa crossover pressure [s]; total roughing time.
- t_1Pa:           time to reach 1 Pa [s].
- t_1e-2Pa:        time to reach 1e-2 Pa [s].
- t_1e-3Pa:        time to reach 1e-3 Pa [s]; NaN when not reached by the end of pump-down.
- log_p_end:       log10 of the pressure at the end of pump-down [Pa]; base pressure level.
- pd_late_slope:   d log10(P) / d log10(t) over the last part of pump-down (t_iso/4 .. t_iso);
                   about -alpha for outgassing, near 0 for a real leak.
- log_ror_slope0:  log10 of the RoR slope over the first 60 s [Pa/s]; total gas load / V.
- ror_slope_ratio: RoR slope over the last 60 s / slope over the first 60 s; 1 = linear.
- ror_curvature:   2c / (b + c) from a quadratic fit P = a + b*tau + c*tau^2, tau = t/T;
                   0 = linear, negative = bending over.
- ror_levelling:   RoR slope over the second half / slope over the first half; < 1 = levelling.
- log_gas_load_per_area: log10(RoR slope0 * V / A) [Pa m/s]; gas load per wall area, using the
                   chamber's known volume and wall area (design data, not fault information).

Spec-normalized features use the tool's design data (V, A, nominal pump speeds, turbo line
size), which an engineer has on the spec sheet; they never use the fault parameters:

- t_1kPa_norm:     t_1kPa / (V / S_rough,nominal); ideal pump-down gives ln(1e5/1e3) = 4.6.
- t_13Pa_norm:     t_13Pa / (V / S_rough,nominal); ideal gives ln(1e5/13) = 8.9.
- log_speed_ratio: log10[(V dP/dt)_RoR / (S_eff,nominal * P_end)]: gas load measured by the RoR
                   over the gas load the nominal turbo stack would need for the observed base
                   pressure, i.e. actual / nominal effective speed. ~0 healthy, < 0 weak turbo
                   side (degraded turbo or restricted turbo line).
"""

import math

import numpy as np
import pandas as pd

from vld import physics

FEATURES = [
    "t_1kPa", "t_13Pa", "t_1Pa", "t_1e-2Pa", "t_1e-3Pa", "log_p_end", "pd_late_slope",
    "log_ror_slope0", "ror_slope_ratio", "ror_curvature", "ror_levelling", "log_gas_load_per_area",
    "t_1kPa_norm", "t_13Pa_norm", "log_speed_ratio",
]

_TIME_TARGETS = {"t_1kPa": 1e3, "t_13Pa": 13.0, "t_1Pa": 1.0, "t_1e-2Pa": 1e-2, "t_1e-3Pa": 1e-3}


def time_to(t, p, target: float) -> float:
    """First time the pressure falls to `target`, interpolated in log pressure; NaN if never."""
    p = np.asarray(p, dtype=float)
    below = np.nonzero(p <= target)[0]
    if below.size == 0:
        return math.nan
    i = below[0]
    if i == 0:
        return float(t[0])
    lp0, lp1 = math.log(p[i - 1]), math.log(p[i])
    f = (math.log(target) - lp0) / (lp1 - lp0)
    return float(t[i - 1] + f * (t[i] - t[i - 1]))


def _slope(t, p, t0: float, t1: float) -> float:
    """Least-squares slope dP/dt of the samples with t0 <= t <= t1."""
    m = (t >= t0) & (t <= t1)
    return float(np.polyfit(t[m], p[m], 1)[0])


def _ratio(a: float, b: float) -> float:
    return a / b if b > 0 else math.nan


def ror_features(t, p) -> dict:
    """RoR features from one rate-of-rise curve (t from valve closing, in s)."""
    t = np.asarray(t, dtype=float)
    p = np.asarray(p, dtype=float)
    span = t[-1]
    s_first = _slope(t, p, 0.0, 60.0)
    s_last = _slope(t, p, span - 60.0, span)
    s_half1 = _slope(t, p, 0.0, span / 2)
    s_half2 = _slope(t, p, span / 2, span)
    c, b, _ = np.polyfit(t / span, p, 2)
    rise = b + c
    return {
        "log_ror_slope0": math.log10(s_first) if s_first > 0 else math.nan,
        "ror_slope_ratio": _ratio(s_last, s_first),
        "ror_curvature": 2 * c / rise if rise > 0 else math.nan,
        "ror_levelling": _ratio(s_half2, s_half1),
    }


def pumpdown_features(t, p) -> dict:
    """Pump-down features from one pump-down curve (log-spaced times, t[0] = 0)."""
    t = np.asarray(t, dtype=float)
    p = np.asarray(p, dtype=float)
    out = {name: time_to(t, p, target) for name, target in _TIME_TARGETS.items()}
    out["log_p_end"] = math.log10(p[-1])
    late = t >= t[-1] / 4
    out["pd_late_slope"] = float(np.polyfit(np.log10(t[late]), np.log10(p[late]), 1)[0])
    return out


def extract(df: pd.DataFrame, manifest: dict) -> pd.DataFrame:
    """Feature table (columns = FEATURES, one row per scenario, same order as `df`)."""
    pd_t = np.asarray(manifest["pd_t"])
    ror_t = np.asarray(manifest["ror_t"])
    rows = [
        {**pumpdown_features(pd_t, pd_p), **ror_features(ror_t, ror_p)}
        for pd_p, ror_p in zip(df["pd_p"], df["ror_p"], strict=True)
    ]
    x = pd.DataFrame(rows, columns=FEATURES, index=df.index)
    # Q = V dP/dt (closed chamber, O'Hanlon Ch. 10 rate-of-rise method), divided by wall area.
    x["log_gas_load_per_area"] = (
        x["log_ror_slope0"] + np.log10(df["volume"]) - np.log10(df["area"])
    )
    tau_rough = df["volume"] / df["rough_speed"]  # V / S: pump-down time constant [s]
    x["t_1kPa_norm"] = x["t_1kPa"] / tau_rough
    x["t_13Pa_norm"] = x["t_13Pa"] / tau_rough
    # Steady state Q = S_eff (P - P_ult) with P_ult << P (O'Hanlon Ch. 10), nominal S_eff from
    # the turbo speed and its line conductance at the observed base pressure.
    p_end = 10.0 ** x["log_p_end"]
    s_nominal = np.array([
        physics.effective_speed(s, physics.line_conductance(physics.Line(d, length), p))
        for s, d, length, p in zip(df["turbo_speed"], df["turbo_d"], df["turbo_L"], p_end,
                                   strict=True)
    ])
    q_ror = 10.0 ** x["log_ror_slope0"] * df["volume"]
    x["log_speed_ratio"] = np.log10(q_ror / (s_nominal * p_end))
    return x
