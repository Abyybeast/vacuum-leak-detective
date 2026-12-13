"""Pressure unit conversion (Pa <-> Torr). Internal units are SI; Torr is for display only."""

import numpy as np

# Standard atmosphere, exact by definition (BIPM SI Brochure, 9th ed.; ISO 2533).
P_ATM = 101325.0  # Pa
# 1 Torr = 1/760 standard atmosphere, exact by definition. = 133.322368... Pa
TORR = P_ATM / 760.0  # Pa per Torr


def pa_to_torr(p_pa):
    """Pressure in Pa -> Torr (works on floats and numpy arrays)."""
    return np.asarray(p_pa, dtype=float) / TORR if np.ndim(p_pa) else float(p_pa) / TORR


def torr_to_pa(p_torr):
    """Pressure in Torr -> Pa (works on floats and numpy arrays)."""
    return np.asarray(p_torr, dtype=float) * TORR if np.ndim(p_torr) else float(p_torr) * TORR
