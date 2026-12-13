"""ChamberGeometry: the single source of truth for the chamber dimensions.

All dimensions are in millimetres here, as on the drawing. This module is the only place
where millimetres become SI metres (inner_volume, wall_area, pump_line, rough_line); the
physics core, the FreeCAD script and the demo all read from it.

Layout: vertical cylinder (axis = z) with a flat bottom plate, a flat lid on an ISO-K DN400
clamp flange, a DN100 ISO-K pump port on the +x side (gate valve, then a short spool towards
the turbo pump), a DN25 ISO-KF gauge port on the -y side, and feet under the bottom plate.
The roughing line is an external KF25 hose that is not drawn.

Standard sizes used (sources):
- ISO-K DN100 (ISO 1609): flange OD 130 mm, thickness 11.94 mm, tube OD 4 in = 101.6 mm.
  Kurt J. Lesker, "ISO HV Flanges Technical Notes", Table 2.
- ISO-K DN400 (ISO 1609): flange OD 440 mm. Leybold catalogue, "Flanges and Fittings".
- ISO-KF DN25 (ISO 2861): flange OD 40 mm. Leybold catalogue, "Flanges and Fittings".
Dimensions marked TODO were not verified against a standard or a datasheet.
"""

import json
import math
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from scipy.integrate import quad

MM = 1e-3  # m per mm


def stub_volume_mm3(R: float, r: float, length: float) -> float:
    """Volume [mm^3] of a radial branch tube of inner radius r that leaves a cylinder of inner
    radius R (axes perpendicular and intersecting) and ends `length` beyond the cylinder
    radius, counting only the part outside the main cylinder.

    With the branch along x and the main axis along z, a branch point (y, z) lies inside the
    main cylinder for x < sqrt(R^2 - y^2). Integrating that over the branch cross-section:
        V_inside = integral_{-r}^{r} 2 sqrt(r^2 - y^2) sqrt(R^2 - y^2) dy
        V        = pi r^2 (R + length) - V_inside
    (plain geometry; the integral is evaluated by quadrature).
    """
    inside, _ = quad(lambda y: 2 * math.sqrt(r * r - y * y) * math.sqrt(R * R - y * y), -r, r)
    return math.pi * r * r * (R + length) - inside


@dataclass(frozen=True)
class ChamberGeometry:
    """Chamber dimensions in mm. Defaults give a ~50 L chamber (matches Phase 1-3)."""

    # Main vessel (304 stainless steel)
    inner_diameter: float = 400.0  # fits the ISO-K DN400 lid flange (tube OD 406.4 mm)
    inner_height: float = 400.0  # bottom plate to lid underside
    wall_thickness: float = 3.0  # TODO: not verified; typical rolled-sheet wall
    bottom_thickness: float = 12.0  # TODO: not verified
    lid_thickness: float = 20.0  # TODO: not verified (flat plate, 1 atm over DN400)
    lid_flange_od: float = 440.0  # ISO-K DN400 (Leybold)
    lid_flange_thickness: float = 16.0  # TODO: not verified for DN400

    # Pump port, DN100 ISO-K, towards the gate valve and the turbo pump (+x side)
    pump_port_d: float = 97.6  # inner diameter: tube OD 101.6 mm minus 2 x 2.0 mm wall
    pump_port_wall: float = 2.0  # TODO: not verified
    pump_port_length: float = 60.0  # from the cylinder radius to the flange face
    pump_port_z: float = 200.0  # centre height above the bottom plate
    pump_flange_od: float = 130.0  # ISO-K DN100 (Lesker)
    pump_flange_thickness: float = 12.0  # 11.94 mm (Lesker), rounded
    gate_valve_length: float = 80.0  # TODO: face-to-face of a DN100 gate valve, not verified
    gate_valve_width: float = 180.0  # TODO: body width, not verified
    gate_valve_height: float = 260.0  # TODO: body height incl. bonnet, not verified
    pump_pipe_length: float = 60.0  # spool between gate valve and turbo inlet

    # Gauge port, DN25 ISO-KF (-y side)
    gauge_port_d: float = 24.0  # TODO: KF25 tube inner diameter, not verified
    gauge_port_wall: float = 1.5  # TODO: not verified
    gauge_port_length: float = 50.0  # from the cylinder radius to the flange face
    gauge_port_z: float = 300.0
    gauge_flange_od: float = 40.0  # ISO-KF DN25 (Leybold)
    gauge_flange_thickness: float = 9.0  # TODO: not verified
    gauge_d: float = 60.0  # TODO: combination gauge body, placeholder
    gauge_length: float = 110.0  # TODO: placeholder

    # Feet
    feet_count: int = 3
    foot_d: float = 40.0
    foot_height: float = 80.0

    # Roughing line: external KF25 hose (not drawn), as in Phase 1
    rough_line_d: float = 24.0
    rough_line_length: float = 1000.0

    # ---- derived quantities in SI (the only mm -> m conversion in the project) ----------------
    def inner_volume(self) -> float:
        """Cavity volume [m^3]: cylinder plus the pump- and gauge-port stubs up to their flange
        faces (the gate valve bore and the gauge are not counted)."""
        R = self.inner_diameter / 2
        v = math.pi * R * R * self.inner_height
        v += stub_volume_mm3(R, self.pump_port_d / 2, self.pump_port_length)
        v += stub_volume_mm3(R, self.gauge_port_d / 2, self.gauge_port_length)
        return v * MM**3

    def wall_area(self) -> float:
        """Inner wall area [m^2] seen by the gas, used for outgassing: cylinder side, bottom,
        lid and the inner surfaces of the port stubs (the saddle cut-outs are neglected)."""
        R = self.inner_diameter / 2
        a = 2 * math.pi * R * self.inner_height + 2 * math.pi * R * R
        for d, length in ((self.pump_port_d, self.pump_port_length),
                          (self.gauge_port_d, self.gauge_port_length)):
            a += math.pi * d * length - math.pi * (d / 2) ** 2  # stub wall minus the hole
        return a * MM**2

    def pump_line(self) -> tuple[float, float]:
        """Turbo line (d, L) [m]: pump port + gate valve + spool, all DN100."""
        length = self.pump_port_length + self.gate_valve_length + self.pump_pipe_length
        return self.pump_port_d * MM, length * MM

    def rough_line(self) -> tuple[float, float]:
        """Roughing line (d, L) [m]."""
        return self.rough_line_d * MM, self.rough_line_length * MM

    # ---- JSON -----------------------------------------------------------------------------------
    def to_dict(self) -> dict:
        return asdict(self)

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {"units": "mm", **self.to_dict()}
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: str | Path) -> "ChamberGeometry":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in names})
