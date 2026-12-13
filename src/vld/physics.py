"""Gas loads, line conductance, effective pump speed and the ODE right-hand side.

Lumped single-volume gas balance (O'Hanlon, A User's Guide to Vacuum Technology, 3rd ed.,
Ch. 10 "Pumpdown"; the throughput balance Q = -V dP/dt):

    V dP/dt = Q_out(t) + Q_leak + Q_virt + Q_perm - S_eff(P) * (P - P_ult)

All quantities are SI: Pa, m, m^3, m^3/s, Pa*m^3/s, s. Gas is air at 20 C.

Coefficients that could not be checked against the printed source are marked TODO.
"""

import math
from dataclasses import dataclass

# --- Constants ---------------------------------------------------------------------------
R_GAS = 8.314462618  # J/(mol K), exact (SI 2019 definition of k_B and N_A)
M_AIR = 0.0289647  # kg/mol, dry air (U.S. Standard Atmosphere, 1976)
T_ROOM = 293.15  # K, 20 C
# Dynamic viscosity of air at 20 C, ~1.81e-5 Pa s (CRC Handbook of Chemistry and Physics,
# "Viscosity of gases"). TODO: confirm the 4th digit against the printed table.
ETA_AIR = 1.81e-5  # Pa s


def mean_speed(temperature: float = T_ROOM, molar_mass: float = M_AIR) -> float:
    """Mean molecular speed v = sqrt(8 R T / (pi M)) [m/s] (kinetic theory; O'Hanlon Ch. 2)."""
    return math.sqrt(8 * R_GAS * temperature / (math.pi * molar_mass))


# --- Conductance -------------------------------------------------------------------------

def conductance_molecular_long_tube(d: float, length: float) -> float:
    """Molecular-flow conductance of a long round tube [m^3/s].

    Knudsen: C = (pi/12) * v * d^3 / L (O'Hanlon Ch. 3, "molecular flow, long tube").
    For air at 20 C this is 12.1 d^3/L in L/s with d, L in cm (checked in the tests).
    """
    return math.pi / 12 * mean_speed() * d**3 / length


def conductance_aperture(d: float) -> float:
    """Molecular-flow conductance of a thin circular aperture [m^3/s].

    C = (v/4) * (pi d^2 / 4) (O'Hanlon Ch. 3, "molecular flow, orifice").
    """
    return mean_speed() / 4 * math.pi * d**2 / 4


def conductance_molecular(d: float, length: float) -> float:
    """Molecular conductance of a tube of any length [m^3/s].

    Dushman's approximation 1/C = 1/C_tube + 1/C_aperture (O'Hanlon Ch. 3). Exact for
    L -> 0 and L -> infinity; within roughly 10-15 % in between (a Clausing factor is exact).
    """
    return 1.0 / (1.0 / conductance_molecular_long_tube(d, length) + 1.0 / conductance_aperture(d))


def conductance_viscous(d: float, length: float, p_mean: float) -> float:
    """Viscous (laminar) conductance of a long round tube [m^3/s].

    Hagen-Poiseuille: C = pi d^4 P_mean / (128 eta L) (O'Hanlon Ch. 3, "viscous flow").
    For air at 20 C this is 180 d^4 P/L in L/s with d, L in cm and P in Torr (checked in tests).
    """
    return math.pi * d**4 * p_mean / (128 * ETA_AIR * length)


@dataclass(frozen=True)
class Line:
    """Pumping line between chamber and pump. `scale` < 1 models a restriction."""

    d: float  # inner diameter [m]
    length: float  # [m]
    scale: float = 1.0


def line_conductance(line: Line, p_mean: float) -> float:
    """Transitional-flow conductance C = C_visc + C_mol [m^3/s].

    Simple sum of the two limits (O'Hanlon Ch. 3 uses Knudsen's interpolation; the plain sum
    is a common approximation that is exact in both limits and can be off by up to ~10-20 %
    in the transition region). The mean line pressure is approximated by the chamber pressure
    (an upper estimate of C_visc; the pump-inlet pressure is not solved for).
    """
    c = conductance_viscous(line.d, line.length, p_mean) + conductance_molecular(
        line.d, line.length
    )
    return line.scale * c


def effective_speed(s_pump: float, conductance: float) -> float:
    """Pump speed seen at the chamber: 1/S_eff = 1/S_p + 1/C (O'Hanlon Ch. 3, series rule)."""
    if math.isinf(conductance):
        return s_pump
    return s_pump * conductance / (s_pump + conductance)


# --- Gas sources and pumps ---------------------------------------------------------------

@dataclass(frozen=True)
class Pump:
    """A pump with constant speed `speed` [m^3/s] and ultimate pressure `p_ult` [Pa]."""

    speed: float
    p_ult: float
    line: Line | None = None  # None: pump mounted directly on the chamber

    def s_eff(self, p: float) -> float:
        if self.line is None:
            return self.speed
        return effective_speed(self.speed, line_conductance(self.line, p))


@dataclass(frozen=True)
class Chamber:
    """Chamber volume, wall area and gas sources (all SI)."""

    volume: float  # V [m^3]
    area: float  # wall area A [m^2]
    q1: float  # outgassing rate per area after t1 [Pa m^3/(s m^2)] = [Pa m/s]
    alpha: float = 1.0  # outgassing decay exponent (1 metals, 0.5 water/polymer diffusion)
    t1: float = 3600.0  # reference time for q1 [s]
    t_min: float = 1.0  # time offset that removes the t -> 0 singularity [s]
    q_leak: float = 0.0  # real leak [Pa m^3/s]
    q_perm: float = 0.0  # permeation [Pa m^3/s]
    v_trap: float = 0.0  # virtual leak trapped volume V_t [m^3]
    c_virtual: float = 0.0  # conductance out of the trapped volume C_v [m^3/s]


def outgassing(chamber: Chamber, t: float) -> float:
    """Q_out(t) = q1 A (t1 / (t + t_min))^alpha [Pa m^3/s].

    Power-law decay of wall outgassing (O'Hanlon Ch. 4, "Outgassing"; alpha ~ 1 for unbaked
    metals, ~ 0.5 for diffusion-limited water/polymers).
    """
    if chamber.q1 == 0.0 or chamber.area == 0.0:
        return 0.0
    return chamber.q1 * chamber.area * (chamber.t1 / (t + chamber.t_min)) ** chamber.alpha


def virtual_leak_flow(chamber: Chamber, p: float, p_trap: float) -> float:
    """Q_virt = C_v (P_t - P) [Pa m^3/s] (throughput through a conductance, O'Hanlon Ch. 3)."""
    return chamber.c_virtual * (p_trap - p)


def rhs_log(t: float, y, chamber: Chamber, pump: Pump | None):
    """ODE right-hand side in log pressure, y = [ln P, ln P_t].

    d(ln P)/dt = (1/(V P)) [Q_out + Q_leak + Q_perm + Q_virt - S_eff (P - P_ult)]
    d(ln P_t)/dt = -Q_virt / (V_t P_t)       (trapped-volume balance, same source)
    `pump=None` means the gate valve is closed (S_eff = 0), as in a rate-of-rise test.
    Log pressure keeps the solver accurate over 10 decades of pressure.
    """
    p = math.exp(y[0])
    p_trap = math.exp(y[1])
    q_virt = virtual_leak_flow(chamber, p, p_trap)
    q_in = outgassing(chamber, t) + chamber.q_leak + chamber.q_perm + q_virt
    q_pump = 0.0 if pump is None else pump.s_eff(p) * (p - pump.p_ult)
    dlnp = (q_in - q_pump) / (chamber.volume * p)
    dlnpt = -q_virt / (chamber.v_trap * p_trap) if chamber.v_trap > 0 else 0.0
    return [dlnp, dlnpt]
