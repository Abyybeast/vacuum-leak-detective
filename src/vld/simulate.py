"""Pump-down and rate-of-rise runs, including the gauge noise model.

Solver: scipy `solve_ivp` with LSODA (switches automatically between stiff and non-stiff
methods) on log pressure, see `physics.rhs_log`.
"""

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.integrate import solve_ivp

from vld import physics
from vld.chamber import ChamberGeometry
from vld.units import P_ATM

RTOL = 1e-8
ATOL = 1e-10  # absolute tolerance on ln P


@dataclass
class Curve:
    """Pressure history: time [s], chamber pressure P [Pa], trapped-volume pressure P_t [Pa]."""

    t: np.ndarray
    p: np.ndarray
    pt: np.ndarray


@dataclass
class PumpdownResult(Curve):
    stage: np.ndarray = field(default_factory=lambda: np.array([]))  # 0 roughing, 1 turbo
    t_cross: float | None = None  # time of the roughing -> turbo crossover [s]

    def time_to(self, p_target: float) -> float | None:
        """First time the pressure falls to `p_target` (log-linear interpolation), or None."""
        below = np.nonzero(self.p <= p_target)[0]
        if below.size == 0:
            return None
        i = below[0]
        if i == 0:
            return float(self.t[0])
        lp0, lp1 = math.log(self.p[i - 1]), math.log(self.p[i])
        f = (math.log(p_target) - lp0) / (lp1 - lp0)
        return float(self.t[i - 1] + f * (self.t[i] - self.t[i - 1]))


@dataclass(frozen=True)
class System:
    """Chamber plus two-stage pumping (roughing pump, then turbo below `p_cross`)."""

    chamber: physics.Chamber
    rough: physics.Pump
    turbo: physics.Pump
    p_cross: float = 13.0  # crossover pressure [Pa] (~0.1 Torr)
    p0: float = P_ATM  # starting pressure [Pa]


def default_system(geometry: ChamberGeometry | None = None) -> System:
    """A ~50 L stainless-steel chamber with a rotary-vane + turbo pump stack.

    Volume, wall area and both pump lines come from `geometry` (chamber.ChamberGeometry, the
    same dimensions as the CAD model). The pump and outgassing numbers are typical
    catalogue/textbook orders of magnitude, not data for a specific product.
    TODO (flagged to the user): replace with real datasheet values.
    """
    g = geometry or ChamberGeometry()
    chamber = physics.Chamber(
        volume=g.inner_volume(),
        area=g.wall_area(),
        # TODO: placeholder. Unbaked stainless steel after 1 h is quoted in the 1e-7..1e-5
        # Pa m/s range (O'Hanlon Ch. 4 tables); 3e-6 is a mid value, not a cited number.
        q1=3e-6,
        alpha=1.0,
    )
    rough = physics.Pump(
        speed=8.0 / 3600,  # 8 m^3/h two-stage rotary vane (typical size for a 50 L chamber)
        p_ult=1.0,  # TODO: placeholder ultimate pressure of a roughing pump, order 0.1-1 Pa
        line=physics.Line(*g.rough_line()),  # KF25 hose
    )
    turbo = physics.Pump(
        speed=0.25,  # 250 L/s turbo (nitrogen speed, typical ISO100 size)
        p_ult=1e-7,  # TODO: placeholder turbo ultimate pressure
        line=physics.Line(*g.pump_line()),  # DN100 port + gate valve + spool
    )
    return System(chamber=chamber, rough=rough, turbo=turbo)


def integrate_stage(
    chamber: physics.Chamber,
    pump: physics.Pump | None,
    t_span: tuple[float, float],
    p0: float,
    pt0: float,
    t_eval=None,
    events=None,
):
    """Integrate one stage (fixed pump, or `pump=None` for a closed valve). Returns a Curve,
    or the raw solve_ivp solution when `events` is given."""
    sol = solve_ivp(
        physics.rhs_log,
        t_span,
        [math.log(p0), math.log(pt0)],
        method="LSODA",
        t_eval=t_eval,
        events=events,
        args=(chamber, pump),
        rtol=RTOL,
        atol=ATOL,
        dense_output=events is not None,
    )
    if not sol.success:
        raise RuntimeError(f"ODE solver failed: {sol.message}")
    if events is not None:
        return sol
    return Curve(t=sol.t, p=np.exp(sol.y[0]), pt=np.exp(sol.y[1]))


def pumpdown(system: System, t_end: float, n_points: int = 400) -> PumpdownResult:
    """Two-stage pump-down from `system.p0`, sampled on log-spaced times up to `t_end`."""
    chamber = system.chamber
    pt0 = system.p0  # trapped volume starts at the same (atmospheric) pressure

    def crossover(t, y, *args):
        return y[0] - math.log(system.p_cross)

    crossover.terminal = True
    crossover.direction = -1

    sol1 = integrate_stage(chamber, system.rough, (0.0, t_end), system.p0, pt0, events=crossover)
    t_cross = float(sol1.t_events[0][0]) if sol1.t_events[0].size else None

    t = np.concatenate([[0.0], np.logspace(0, math.log10(t_end), n_points - 1)])
    stage = np.zeros(t.size, dtype=int)
    y = np.empty((2, t.size))
    if t_cross is None:
        y[:] = sol1.sol(t)
    else:
        rough = t < t_cross
        y[:, rough] = sol1.sol(t[rough])
        y_cross = sol1.y[:, -1]
        sol2 = integrate_stage(
            chamber, system.turbo, (t_cross, t_end), math.exp(y_cross[0]), math.exp(y_cross[1]),
            events=[],
        )
        y[:, ~rough] = sol2.sol(t[~rough])
        stage[~rough] = 1
    return PumpdownResult(t=t, p=np.exp(y[0]), pt=np.exp(y[1]), stage=stage, t_cross=t_cross)


def rate_of_rise(
    chamber: physics.Chamber,
    t_iso: float,
    p_start: float,
    pt_start: float,
    duration: float = 300.0,
    dt: float = 1.0,
) -> Curve:
    """Rate-of-rise test: close the gate valve at `t_iso` (S_eff = 0) and record P.

    Returned time is measured from valve closing (0..duration, every `dt`). The outgassing
    clock keeps running from pump start, so Q_out uses t_iso + t.
    """
    t_rel = np.arange(0.0, duration + dt / 2, dt)
    curve = integrate_stage(
        chamber, None, (t_iso, t_iso + duration), p_start, pt_start, t_eval=t_iso + t_rel
    )
    return Curve(t=t_rel, p=curve.p, pt=curve.pt)


def gauge(
    p,
    rng: np.random.Generator,
    pirani_noise: float = 0.10,
    ion_noise: float = 0.10,
    p_switch: float = 0.1,
    sig_digits: int = 3,
    scale_pirani: float = 1.0,
    scale_ion: float = 1.0,
) -> np.ndarray:
    """Simulated gauge reading of true pressure `p` [Pa].

    Pirani gauge above `p_switch`, ion gauge below (blended over one decade). Each has a systematic calibration factor
    (`scale_*`, constant for one gauge) and multiplicative log-normal sample noise
    (sigma = relative noise). The reading is rounded to `sig_digits` significant digits
    (finite display resolution).
    TODO: the default noise levels are placeholders; real values are in the gauge datasheet.
    """
    p = np.asarray(p, dtype=float)
    # Combination gauge: blend ion -> Pirani log-linearly over one decade centred on p_switch,
    # so there is no step in the reading at the handover.
    w = np.clip(np.log10(p / p_switch) + 0.5, 0.0, 1.0)  # 0 = ion gauge, 1 = Pirani
    sigma = (1 - w) * ion_noise + w * pirani_noise
    scale = np.exp((1 - w) * np.log(scale_ion) + w * np.log(scale_pirani))
    reading = p * scale * np.exp(sigma * rng.standard_normal(p.shape))
    exponent = np.floor(np.log10(reading)) - (sig_digits - 1)
    return np.round(reading / 10.0**exponent) * 10.0**exponent
