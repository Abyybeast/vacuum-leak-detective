"""Build the parametric vacuum chamber in FreeCAD (Part workbench) and export it.

Run headless with FreeCADCmd, normally through `uv run vld cad`:
    VLD_CAD_GEOMETRY=cad/geometry.json VLD_CAD_OUT=cad/out FreeCADCmd cad/build_chamber.py

Reads the dimensions (mm) from geometry.json, which is written from vld.chamber.ChamberGeometry;
no dimension is defined in this file. Writes to VLD_CAD_OUT:
    chamber.FCStd, chamber.step, chamber.stl, cavity.stl, parts/<name>.stl, report.json
Part names are stable because the drawing and the Blender scene refer to them.
Coordinates: z up along the chamber axis, z = 0 at the top of the bottom plate (inner floor),
pump port along +x, gauge port along -y, chamber axis through the origin.
"""

import json
import math
import os
import sys
import traceback

import FreeCAD as App
import Import
import MeshPart
import Part

V = App.Vector
PARTS = ["body", "lid", "lid_flange", "pump_port", "pump_pipe", "gate_valve", "gauge_port",
         "gauge", "feet"]


def cyl(r, h, base, direction):
    return Part.makeCylinder(r, h, base, direction)


def tube_with_flange(g, R, r, wall, length, flange_od, flange_t, axis):
    """Radial port stub leaving the main cylinder along `axis` (unit vector in the xy plane):
    tube of inner radius r up to `length` beyond the cylinder radius, flange at its end, and
    the part inside the main vessel's outer surface removed so it sits on the wall."""
    outer_r_main = R + g["wall_thickness"]
    end = R + length
    tube = cyl(r + wall, end, V(0, 0, 0), axis)
    flange = cyl(flange_od / 2, flange_t, axis * (end - flange_t), axis)
    solid = tube.fuse(flange)
    solid = solid.cut(cyl(outer_r_main, 4 * g["inner_height"], V(0, 0, -2 * g["inner_height"]),
                          V(0, 0, 1)))
    return solid.cut(cyl(r, end + 1, V(0, 0, 0), axis))


def build(g):
    R = g["inner_diameter"] / 2
    H = g["inner_height"]
    w = g["wall_thickness"]
    zp, zg = g["pump_port_z"], g["gauge_port_z"]
    rp, rg = g["pump_port_d"] / 2, g["gauge_port_d"] / 2
    ex, ey, ez = V(1, 0, 0), V(0, -1, 0), V(0, 0, 1)
    pump_axis_base = V(0, 0, zp)
    gauge_axis_base = V(0, 0, zg)

    def at(shape, base):
        s = shape.copy()
        s.translate(base)
        return s

    shapes = {}

    # Body: cylindrical shell + bottom plate, with the two port bores.
    shell = cyl(R + w, H - g["lid_flange_thickness"], V(0, 0, 0), ez).cut(cyl(R, H, V(0, 0, 0), ez))
    bottom = cyl(R + w, g["bottom_thickness"], V(0, 0, -g["bottom_thickness"]), ez)
    body = shell.fuse(bottom)
    body = body.cut(at(cyl(rp, R + w + 1, V(0, 0, 0), ex), pump_axis_base))
    body = body.cut(at(cyl(rg, R + w + 1, V(0, 0, 0), ey), gauge_axis_base))
    shapes["body"] = body.removeSplitter()

    # Lid flange (welded ring, top face at z = H) and the lid on top of it.
    lft = g["lid_flange_thickness"]
    shapes["lid_flange"] = cyl(g["lid_flange_od"] / 2, lft, V(0, 0, H - lft), ez).cut(
        cyl(R, lft + 2, V(0, 0, H - lft - 1), ez))
    shapes["lid"] = cyl(g["lid_flange_od"] / 2, g["lid_thickness"], V(0, 0, H), ez)

    # Pump port stub with its DN100 flange.
    pump = tube_with_flange(g, R, rp, g["pump_port_wall"], g["pump_port_length"],
                            g["pump_flange_od"], g["pump_flange_thickness"], ex)
    shapes["pump_port"] = at(pump, pump_axis_base).removeSplitter()

    # Gate valve body (box with a DN100 bore), then the spool towards the turbo pump.
    x0 = R + g["pump_port_length"]
    gl, gw, gh = g["gate_valve_length"], g["gate_valve_width"], g["gate_valve_height"]
    below = 0.35 * gh  # bore sits low in the body; the bonnet with the gate is above it
    valve = Part.makeBox(gl, gw, gh, V(x0, -gw / 2, zp - below))
    valve = valve.cut(cyl(rp, gl + 2, V(x0 - 1, 0, zp), ex))
    shapes["gate_valve"] = valve
    x1 = x0 + gl
    pl = g["pump_pipe_length"]
    ft = g["pump_flange_thickness"]
    pipe = cyl(rp + g["pump_port_wall"], pl, V(x1, 0, zp), ex)
    pipe = pipe.fuse(cyl(g["pump_flange_od"] / 2, ft, V(x1, 0, zp), ex))
    pipe = pipe.fuse(cyl(g["pump_flange_od"] / 2, ft, V(x1 + pl - ft, 0, zp), ex))
    shapes["pump_pipe"] = pipe.cut(cyl(rp, pl + 2, V(x1 - 1, 0, zp), ex)).removeSplitter()

    # Gauge port stub (KF25) and the gauge head on it.
    gauge_port = tube_with_flange(g, R, rg, g["gauge_port_wall"], g["gauge_port_length"],
                                  g["gauge_flange_od"], g["gauge_flange_thickness"], ey)
    shapes["gauge_port"] = at(gauge_port, gauge_axis_base).removeSplitter()
    y0 = R + g["gauge_port_length"]
    shapes["gauge"] = cyl(g["gauge_d"] / 2, g["gauge_length"], V(0, -y0, zg), ey)

    # Feet under the bottom plate.
    feet = None
    rf = 0.7 * R
    for i in range(int(g["feet_count"])):
        a = 2 * math.pi * i / g["feet_count"] + math.pi / 2
        foot = cyl(g["foot_d"] / 2, g["foot_height"],
                   V(rf * math.cos(a), rf * math.sin(a), -g["bottom_thickness"] - g["foot_height"]), ez)
        feet = foot if feet is None else feet.fuse(foot)
    shapes["feet"] = feet

    # Cavity: the gas volume up to the port flange faces.
    cavity = cyl(R, H, V(0, 0, 0), ez)
    cavity = cavity.fuse(at(cyl(rp, R + g["pump_port_length"], V(0, 0, 0), ex), pump_axis_base))
    cavity = cavity.fuse(at(cyl(rg, R + g["gauge_port_length"], V(0, 0, 0), ey), gauge_axis_base))
    return shapes, cavity.removeSplitter()


def _bbox(shape):
    b = shape.BoundBox
    return [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]


def write_stl(shape, path):
    mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.05, AngularDeflection=0.0873,
                                  Relative=False)
    mesh.write(path)


def main():
    geometry_path = os.environ["VLD_CAD_GEOMETRY"]
    out = os.environ["VLD_CAD_OUT"]
    os.makedirs(os.path.join(out, "parts"), exist_ok=True)
    with open(geometry_path, encoding="utf-8") as f:
        g = json.load(f)

    shapes, cavity = build(g)
    doc = App.newDocument("chamber")
    objects = []
    for name in PARTS:
        obj = doc.addObject("Part::Feature", name)
        obj.Label = name
        obj.Shape = shapes[name]
        objects.append(obj)
        write_stl(shapes[name], os.path.join(out, "parts", f"{name}.stl"))
    cav = doc.addObject("Part::Feature", "cavity")
    cav.Label = "cavity"
    cav.Shape = cavity
    cav.Visibility = False
    doc.recompute()
    doc.saveAs(os.path.join(out, "chamber.FCStd"))
    Import.export(objects, os.path.join(out, "chamber.step"))
    write_stl(Part.makeCompound([shapes[n] for n in PARTS]), os.path.join(out, "chamber.stl"))
    write_stl(cavity, os.path.join(out, "cavity.stl"))

    report = {
        "freecad_version": ".".join(App.Version()[:3]),
        "cavity_volume_mm3": cavity.Volume,
        "cavity_valid": cavity.isValid(),
        "parts": {n: {"volume_mm3": shapes[n].Volume, "valid": shapes[n].isValid()} for n in PARTS},
        "bounding_box_mm": _bbox(Part.makeCompound([shapes[n] for n in PARTS])),
    }
    with open(os.path.join(out, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"VLD_CAD_OK cavity_volume_mm3={cavity.Volume:.1f}")


try:
    main()
except Exception:  # noqa: BLE001 - report any FreeCAD error, then exit non-zero
    traceback.print_exc()
    print("VLD_CAD_FAILED")
    sys.exit(1)
