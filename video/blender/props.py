"""Video-only props for the explainer scenes (procedural, no downloaded assets).

All sizes are in mm and converted with MM; the chamber geometry follows cad/geometry.json
(cavity 400 mm diameter x 400 mm high, axis = z through the origin, lid seal at z = 400,
pump line along +x at z = 200, gauge along -y). These props are illustrations: they are drawn
to explain a fault, not modelled from a real part.
"""

import math
import random

import bpy
from mathutils import Vector

MM = 0.001
CAVITY_R, CAVITY_H = 200.0, 400.0
PORT_Z, PORT_R = 200.0, 48.8  # pump port axis height and inner radius
SEAL_Z, ORING_R = 400.0, 211.0  # lid seal plane and O-ring centre radius
LEAK_ANGLE = math.radians(-80)  # where the lid seal leaks: at the edge of the cut-away, so
# the seal section and the air coming in are both in view
TURBO_X0, TURBO_X1, TURBO_R = 400.0, 580.0, 80.0

# MATLAB colour order (CLAUDE.md): gas colour by source (spec of Task 5)
RESIDUAL = "#4DBEEE"
WALL_GAS = "#EDB120"
LEAK_AIR = "#D95319"
TRAPPED = "#7E2F8E"


def rgb(hex_colour):
    """sRGB hex -> linear RGB tuple (Blender colours are linear)."""
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    h = hex_colour.lstrip("#")
    return tuple(lin(int(h[i:i + 2], 16)) for i in (0, 2, 4))


def v(x, y, z):
    return Vector((x * MM, y * MM, z * MM))


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


# ---- materials -----------------------------------------------------------------------------------
def glow_material(name, hex_colour, strength=1.6):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    col = (*rgb(hex_colour), 1)
    bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Emission Color"].default_value = col
    bsdf.inputs["Emission Strength"].default_value = strength
    bsdf.inputs["Roughness"].default_value = 0.4
    return mat


def plain_material(name, colour, metallic=0.0, roughness=0.5, coat=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*colour, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if coat:
        bsdf.inputs["Coat Weight"].default_value = coat
    return mat


def give(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


# ---- primitives ----------------------------------------------------------------------------------
def cylinder_x(name, x0, x1, r, y=0.0, z=PORT_Z, verts=64):
    """Cylinder along +x from x0 to x1 [mm]."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r * MM, depth=(x1 - x0) * MM,
                                        location=v((x0 + x1) / 2, y, z),
                                        rotation=(0, math.pi / 2, 0))
    obj = bpy.context.active_object
    obj.name = name
    bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
    return obj


def box(name, lo, hi):
    """Axis-aligned box between corners lo and hi [mm]."""
    centre = [(a + b) / 2 for a, b in zip(lo, hi, strict=True)]
    bpy.ops.mesh.primitive_cube_add(size=1, location=v(*centre))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = [(b - a) * MM for a, b in zip(lo, hi, strict=True)]
    bpy.ops.object.transform_apply(scale=True)
    return obj


def torus(name, major, minor, z, segments=128):
    bpy.ops.mesh.primitive_torus_add(major_radius=major * MM, minor_radius=minor * MM,
                                     major_segments=segments, minor_segments=24,
                                     location=v(0, 0, z))
    obj = bpy.context.active_object
    obj.name = name
    bpy.ops.object.shade_smooth()
    return obj


def sphere(name, centre, r, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r * MM, location=v(*centre))
    obj = bpy.context.active_object
    obj.name = name
    bpy.ops.object.shade_smooth()
    return give(obj, mat)


# ---- cut-away ------------------------------------------------------------------------------------
def cut(objs, lo, hi, section_mat, name="cutter"):
    """Boolean-subtract the box lo..hi from every object; the new faces get section_mat."""
    cutter = box(name, lo, hi)
    give(cutter, section_mat)
    cutter.hide_render = True
    cutter.display_type = "WIRE"
    for obj in objs:
        mod = obj.modifiers.new("cutaway", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.object = cutter
        if hasattr(mod, "material_mode"):
            mod.material_mode = "TRANSFER"
    return cutter


def chamber_cutaway(objs, section_mat, extra=()):
    """Remove the front quarter of the chamber (towards the camera, -y side of the pump line)
    so the inside and the pump port are visible; the gauge and the gate valve stay whole."""
    parts = [objs[n] for n in ("body", "lid", "lid_flange", "pump_port")] + list(extra)
    return cut(parts, (35, -260, -100), (259, -4, 440), section_mat)


# ---- gas molecules -------------------------------------------------------------------------------
class Gas:
    """Molecules drawn as glowing spheres (geometry nodes instance a sphere on each vertex).

    Each molecule starts at a source point, drifts to a random point in the cavity, then into
    the pump port and down the pump line, and starts again: a visual of gas load and pumping,
    not a gas-dynamics simulation. `period` sets how long one trip takes (frames);
    `pipe_slow` > 1 slows molecules in the pump line (restriction)."""

    def __init__(self, name, colour, n, sources, period=(140, 260), radius=5.0, seed=1,
                 pipe_slow=1.0, rng=None):
        self.rng = rng or random.Random(seed)
        self.n = n
        self.pipe_slow = pipe_slow
        r = self.rng
        self.mols = []
        for i in range(n):
            src = sources(r, i)
            mid = random_in_cavity(r)
            mouth = (CAVITY_R + 5, r.uniform(-0.6, 0.6) * PORT_R, PORT_Z + r.uniform(-0.6, 0.6)
                     * PORT_R)
            self.mols.append({
                "src": Vector(src), "mid": Vector(mid), "mouth": Vector(mouth),
                "T": r.uniform(*period), "phase": r.random(),
                "w": [(r.uniform(0.04, 0.11), r.uniform(0, 6.3)) for _ in range(3)],
                "size": r.uniform(0.8, 1.2),
            })
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(0, 0, 0)] * n, [], [])
        mesh.attributes.new("size", "FLOAT", "POINT")
        self.obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(self.obj)
        self.obj.modifiers.new("molecules", "NODES").node_group = _instancer(
            name, radius, glow_material(name, colour))
        self.amount = 1.0  # fraction of molecules shown (set per frame by a scene)

    def position(self, m, f):
        u = (f / m["T"] + m["phase"]) % 1.0
        pipe_end = Vector((TURBO_X0 + 20, m["mouth"].y * 0.5, PORT_Z + (m["mouth"].z - PORT_Z)
                           * 0.5))
        a, b = 0.5, 0.85  # source->mid, mid->port mouth, then down the pump line
        if self.pipe_slow > 1:
            b = 1 - 0.15 * self.pipe_slow  # more of the trip is spent in the line
        if u < a:
            p = m["src"].lerp(m["mid"], smooth(u / a))
        elif u < b:
            p = m["mid"].lerp(m["mouth"], smooth((u - a) / (b - a)))
        else:
            p = m["mouth"].lerp(pipe_end, (u - b) / (1 - b))
        wiggle = 10.0 * (1 - smooth((u - b) / 0.05)) if u > b else 10.0
        p = p + Vector([wiggle * math.sin(k * f + ph) for k, ph in m["w"]])
        if p.x < CAVITY_R:  # stay inside the cavity
            rr = math.hypot(p.x, p.y)
            if rr > CAVITY_R - 6:
                p.x, p.y = p.x * (CAVITY_R - 6) / rr, p.y * (CAVITY_R - 6) / rr
            p.z = min(max(p.z, 6.0), CAVITY_H - 6)
        size = m["size"] * smooth(u / 0.04) * smooth((1 - u) / 0.04)
        return p, size

    def update(self, frame):
        co, sizes = [], []
        shown = int(round(self.amount * self.n))
        for i, m in enumerate(self.mols):
            p, s = self.position(m, frame)
            co.extend((p.x * MM, p.y * MM, p.z * MM))
            sizes.append(s if i < shown else 0.0)
        mesh = self.obj.data
        mesh.vertices.foreach_set("co", co)
        mesh.attributes["size"].data.foreach_set("value", sizes)
        mesh.update()


def _instancer(name, radius, mat):
    ng = bpy.data.node_groups.new(f"{name}_instancer", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nodes, links = ng.nodes, ng.links
    gin, gout = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")
    ico = nodes.new("GeometryNodeMeshIcoSphere")
    ico.inputs["Radius"].default_value = radius * MM
    ico.inputs["Subdivisions"].default_value = 2
    inst = nodes.new("GeometryNodeInstanceOnPoints")
    size = nodes.new("GeometryNodeInputNamedAttribute")
    size.data_type = "FLOAT"
    size.inputs["Name"].default_value = "size"
    setmat = nodes.new("GeometryNodeSetMaterial")
    setmat.inputs["Material"].default_value = mat
    links.new(gin.outputs[0], inst.inputs["Points"])
    links.new(ico.outputs["Mesh"], inst.inputs["Instance"])
    links.new(size.outputs["Attribute"], inst.inputs["Scale"])
    links.new(inst.outputs["Instances"], setmat.inputs["Geometry"])
    links.new(setmat.outputs["Geometry"], gout.inputs[0])
    return ng


def random_in_cavity(r):
    a, rr = r.uniform(0, 2 * math.pi), CAVITY_R * 0.92 * math.sqrt(r.random())
    return (rr * math.cos(a), rr * math.sin(a), r.uniform(20, CAVITY_H - 20))


def residual_source(r, i):
    return random_in_cavity(r)


def wall_source(r, i):
    """A point on the inner wall, floor or lid underside (outgassing)."""
    k = r.random()
    a = r.uniform(0, 2 * math.pi)
    if k < 0.65:
        return (CAVITY_R * math.cos(a), CAVITY_R * math.sin(a), r.uniform(5, CAVITY_H - 5))
    rr = CAVITY_R * math.sqrt(r.random())
    return (rr * math.cos(a), rr * math.sin(a), 2.0 if k < 0.85 else CAVITY_H - 2)


def leak_source(r, i):
    """The inner edge of the lid seal at the leak."""
    a = LEAK_ANGLE + math.radians(2.5) + r.uniform(-0.015, 0.015)  # just inside the cut
    return ((CAVITY_R - 2) * math.cos(a), (CAVITY_R - 2) * math.sin(a), SEAL_Z - 4)


# ---- turbo pump ----------------------------------------------------------------------------------
class Turbo:
    """Turbo pump at the end of the pump line (illustration): housing with a cut-away window
    and a bladed rotor that spins at `speed` [rad/frame]."""

    def __init__(self, mats, section_mat, speed=0.12, window=True):
        steel = mats["brushed_steel"]
        housing = give(cylinder_x("turbo_housing", TURBO_X0 + 12, TURBO_X1, TURBO_R), steel)
        flange = give(cylinder_x("turbo_flange", TURBO_X0, TURBO_X0 + 12, TURBO_R + 18), steel)
        base = give(box("turbo_stand", (TURBO_X0 + 70, -30, -92), (TURBO_X0 + 110, 30, PORT_Z -
                                                                       TURBO_R + 4)),
                    mats["anodised_aluminium"])
        if window:  # hollow housing with a window cut into its front-top quarter
            hollow = give(cylinder_x("turbo_hollow", TURBO_X0 - 1, TURBO_X1 - 15, TURBO_R - 4),
                          section_mat)
            hollow.hide_render = True
            mod = housing.modifiers.new("hollow", "BOOLEAN")
            mod.operation, mod.object = "DIFFERENCE", hollow
            cut([housing, flange], (TURBO_X0 - 5, -TURBO_R - 30, PORT_Z),
                (TURBO_X1 - 25, 0, PORT_Z + TURBO_R + 30), section_mat, "turbo_cutter")
        self.parts = [housing, flange, base]
        self.rotor = self._rotor(mats)
        self.speed = speed

    def _rotor(self, mats):
        pivot = bpy.data.objects.new("rotor", None)
        bpy.context.collection.objects.link(pivot)
        pivot.location = v(0, 0, PORT_Z)
        blade_mat = plain_material("blade", (0.62, 0.63, 0.66), metallic=1.0, roughness=0.28)
        pieces = [cylinder_x("rotor_shaft", TURBO_X0 + 20, TURBO_X1 - 20, 16, verts=32)]
        n_blades = 14
        for k, x in enumerate(range(int(TURBO_X0) + 35, int(TURBO_X1) - 30, 24)):
            for j in range(n_blades):
                a = 2 * math.pi * (j + 0.5 * (k % 2)) / n_blades
                bpy.ops.mesh.primitive_cube_add(size=1)
                b = bpy.context.active_object
                b.scale = (6 * MM, 18 * MM, (TURBO_R - 22) * MM)
                b.rotation_euler = (a, 0.55 if k % 2 == 0 else -0.55, 0)
                r = (TURBO_R - 22) / 2 + 16
                b.location = v(x, -r * math.sin(a), PORT_Z + r * math.cos(a))
                pieces.append(b)
        for p in pieces:
            p.select_set(True)
        bpy.context.view_layer.objects.active = pieces[0]
        bpy.ops.object.join()
        rotor = give(pieces[0], blade_mat)
        rotor.name = "rotor_blades"
        bpy.context.view_layer.update()
        rotor.parent = pivot
        rotor.matrix_parent_inverse = pivot.matrix_world.inverted()
        return pivot

    def update(self, frame):
        self.rotor.rotation_euler = (self.speed * frame, 0, 0)


# ---- seal, fixture, spool ------------------------------------------------------------------------
def oring(mat, name="oring"):
    return give(torus(name, ORING_R, 5.5, SEAL_Z), mat)


def leak_glow(strength=40.0):
    a = LEAK_ANGLE
    return sphere("leak_glow", ((ORING_R + 12) * math.cos(a), (ORING_R + 12) * math.sin(a),
                                SEAL_Z), 10, glow_material("leak_glow", LEAK_AIR, strength))


def screw_fixture(mats, section_mat):
    """A fixture block bolted to the floor; the screw closes a blind hole and traps gas below
    its tip (a classic virtual leak). Placed on the cut plane y = -4 so the section shows it."""
    x0, y0 = 120.0, -4.0
    block = give(box("fixture", (x0 - 45, y0 - 30, 0), (x0 + 45, y0 + 30, 40)),
                 mats["anodised_aluminium"])
    hole = give(_cyl_z("hole", x0, y0, 5.5, 8, 41), section_mat)
    hole.hide_render = True
    mod = block.modifiers.new("hole", "BOOLEAN")
    mod.operation, mod.object = "DIFFERENCE", hole
    screw = give(_cyl_z("screw", x0, y0, 5.0, 22, 56), mats["brushed_steel"])
    head = give(_cyl_z("screw_head", x0, y0, 9.0, 40, 47), mats["brushed_steel"])
    pocket = give(_cyl_z("pocket", x0, y0, 5.0, 8.5, 21.5), glow_material("pocket", TRAPPED, 3))
    return [block, screw, head, pocket], pocket, Vector((x0, y0, 44))


def _cyl_z(name, x, y, r, z0, z1):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=r * MM, depth=(z1 - z0) * MM,
                                        location=v(x, y, (z0 + z1) / 2))
    obj = bpy.context.active_object
    obj.name = name
    bpy.ops.object.shade_smooth()
    return obj


def pinched_spool(mat, x0=340.0, x1=400.0, r=65.0, wall=2.5, pinch=0.45):
    """Replacement for pump_pipe whose middle is squeezed to (1 - pinch) of its radius."""
    rings, seg = 24, 64
    verts, faces = [], []
    for i in range(rings + 1):
        t = i / rings
        x = x0 + t * (x1 - x0)
        rr = r * (1 - pinch * math.sin(math.pi * t) ** 2)
        for j in range(seg):
            a = 2 * math.pi * j / seg
            verts.append(((x) * MM, rr * math.cos(a) * MM, (PORT_Z + rr * math.sin(a)) * MM))
    for i in range(rings):
        for j in range(seg):
            a, b = i * seg + j, i * seg + (j + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    mesh = bpy.data.meshes.new("pinched_spool")
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new("pinched_spool", mesh)
    bpy.context.collection.objects.link(obj)
    obj.modifiers.new("wall", "SOLIDIFY").thickness = wall * MM
    for p in obj.data.polygons:
        p.use_smooth = True
    return give(obj, mat)


# ---- gauge display -------------------------------------------------------------------------------
class GaugeBar:
    """Bar meter on the gauge face (no digits): lit segments = log pressure. It falls while
    the chamber pumps down, then stalls; the last segment blinks."""

    def __init__(self, n=10, face_y=-361.0, z=300.0):
        self.on = glow_material("seg_on", "#77AC30", 2.5)
        self.warn = glow_material("seg_warn", WALL_GAS, 3)
        self.off = plain_material("seg_off", (0.02, 0.025, 0.02), roughness=0.3)
        bezel = give(box("gauge_face", (-26, face_y - 1.5, z - 13), (26, face_y + 0.5, z + 13)),
                     plain_material("bezel", (0.01, 0.01, 0.012), roughness=0.25))
        self.segments = []
        for k in range(n):
            x = -21 + k * 4.7
            seg = give(box(f"seg{k}", (x, face_y - 2.2, z - 7), (x + 3.4, face_y - 1.4, z + 7)),
                       self.off)
            self.segments.append(seg)
        self.parts = [bezel, *self.segments]

    def update(self, frame, lit, blink):
        for k, seg in enumerate(self.segments):
            if k < lit - 1 or (k == lit - 1 and not blink):
                mat = self.on
            elif k == lit - 1:
                mat = self.warn if (frame // 12) % 2 == 0 else self.off
            else:
                mat = self.off
            seg.data.materials[0] = mat


# ---- helium leak detector ------------------------------------------------------------------------
class LeakDetector:
    """Helium leak detector on the floor, hose and sniffer wand. The wand tip follows the lid
    seal; its lamp and the detector's lamp light up near the leak."""

    def __init__(self, floor_z, at=(-330.0, -470.0)):
        body = plain_material("detector", (0.72, 0.73, 0.75), roughness=0.45, coat=0.3)
        dark = plain_material("detector_dark", (0.03, 0.03, 0.035), roughness=0.4)
        x, y = at
        self.box = give(box("detector", (x - 160, y - 110, floor_z), (x + 160, y + 110,
                                                                     floor_z + 190)), body)
        self.screen = give(box("detector_screen", (x - 90, y - 112, floor_z + 90),
                               (x + 40, y - 110, floor_z + 160)), dark)
        self.lamp_on = glow_material("lamp_on", "#A2142F", 25)
        self.lamp_off = plain_material("lamp_off", (0.08, 0.01, 0.01), roughness=0.3)
        self.lamp = sphere("detector_lamp", (x + 100, y - 108, floor_z + 140), 12, self.lamp_off)
        self.port = Vector((x + 120, y + 40, floor_z + 190))
        self.wand = give(_cyl_z("wand", 0, 0, 12, 0, 220),
                         plain_material("wand", (0.75, 0.55, 0.05), roughness=0.4))
        self.tip = sphere("wand_tip", (0, 0, 0), 10, self.lamp_off)
        self.hose = self._hose()
        self.parts = [self.box, self.screen, self.lamp, self.wand, self.tip, self.hose]

    def _hose(self):
        curve = bpy.data.curves.new("hose", "CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = 6 * MM
        curve.bevel_resolution = 4
        spline = curve.splines.new("BEZIER")
        spline.bezier_points.add(2)
        obj = bpy.data.objects.new("hose", curve)
        bpy.context.collection.objects.link(obj)
        obj.data.materials.append(plain_material("hose", (0.05, 0.12, 0.3), roughness=0.5))
        return obj

    def update(self, angle, alarm, frame):
        """Wand tip at the lid seal (radius 228 mm, height 400 mm) at `angle`."""
        tip = Vector(((ORING_R + 17) * math.cos(angle), (ORING_R + 17) * math.sin(angle),
                      SEAL_Z))
        out = Vector((math.cos(angle), math.sin(angle), 0.55)).normalized()
        self.tip.location = tip * MM
        self.wand.location = (tip + out * 8) * MM
        self.wand.rotation_euler = out.to_track_quat("Z", "Y").to_euler()
        handle = tip + out * 230
        pts = self.hose.data.splines[0].bezier_points
        mid = (handle + self.port) / 2 + Vector((0, 0, -120))
        for p, co in zip(pts, (self.port, mid, handle), strict=True):
            p.co = co * MM
            p.handle_left_type = p.handle_right_type = "AUTO"
        on = alarm and (frame // 6) % 2 == 0
        self.lamp.data.materials[0] = self.lamp_on if on else self.lamp_off
        self.tip.data.materials[0] = self.lamp_on if on else self.lamp_off
