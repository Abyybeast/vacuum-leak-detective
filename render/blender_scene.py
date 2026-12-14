"""Blender scene of the chamber: hero still, turntable and exploded view (Cycles).

Run headless:  blender -b -P render/blender_scene.py -- --mode hero --parts cad/out/parts --out DIR
Normally started by `uv run vld render`, which also times the frames.

Every part STL from cad/out/parts/ gets a procedural material chosen by its name (no
downloaded textures). Frames are written one file per frame (frame_0001.png) so two machines
can render different frame ranges into the same synced folder without writing the same file.
Each finished frame prints a line `VLD_FRAME <n> <seconds> <path>` for the wrapper.
"""

import argparse
import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

MM = 0.001  # STL files are in mm, Blender works in m

# Part name -> material. Names are fixed by cad/build_chamber.py.
STEEL = ("body", "lid", "lid_flange", "pump_port", "pump_pipe", "gauge_port")
MATERIAL_OF = {**{p: "brushed_steel" for p in STEEL}, "gate_valve": "anodised_aluminium",
               "gauge": "matte_black", "feet": "rubber"}

# Exploded view: offset [m] of each part when fully apart. The feet stay on the floor; the
# body lifts by LIFT and every other part moves away from it along its own axis (pump line +x,
# gauge -y, lid and lid flange up).
LIFT = 0.12
EXPLODE = {
    "body": (0, 0, LIFT),
    "lid": (0, 0, LIFT + 0.34), "lid_flange": (0, 0, LIFT + 0.17),
    "pump_port": (0.07, 0, LIFT), "gate_valve": (0.20, 0, LIFT), "pump_pipe": (0.33, 0, LIFT),
    "gauge_port": (0, -0.07, LIFT), "gauge": (0, -0.19, LIFT),
}

MODES = {  # resolution, frame count, samples
    "hero": ((3840, 2160), 1, 256),
    "turntable": ((1920, 1080), 120, 96),
    "exploded": ((1920, 1080), 120, 96),
}
FPS = 30


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(prog="blender_scene.py")
    ap.add_argument("--mode", choices=sorted(MODES), default="hero")
    ap.add_argument("--parts", required=True, help="folder with <part>.stl files")
    ap.add_argument("--out", required=True, help="output folder for PNG frames")
    ap.add_argument("--frames", default=None, help="range A-B (1-based), default all")
    ap.add_argument("--camera", choices=("hero", "top", "side"), default="hero")
    ap.add_argument("--cycles-device", default="CPU", help="OPTIX, CUDA, METAL, HIP or CPU")
    ap.add_argument("--samples", type=int, default=None, help="override the mode's samples")
    ap.add_argument("--percent", type=int, default=100, help="resolution percentage (tests)")
    ap.add_argument("--resolution", default=None, help="override the mode's size, e.g. 2560x1440")
    ap.add_argument("--resume", action="store_true",
                    help="skip frames whose PNG already exists (continue an interrupted run)")
    ap.add_argument("--length", type=int, default=None, help="animation length in frames")
    ap.add_argument("--save-blend", default=None, help="also save the scene as a .blend file")
    return ap.parse_args(argv)


# ---- scene ---------------------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_parts(folder):
    objs = {}
    for stl in sorted(Path(folder).glob("*.stl")):
        bpy.ops.wm.stl_import(filepath=str(stl), global_scale=MM)
        obj = bpy.context.selected_objects[0]
        obj.name = stl.stem
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.remove_doubles(threshold=1e-6)  # STL stores loose triangles
        bpy.ops.mesh.tris_convert_to_quads()
        bpy.ops.object.mode_set(mode="OBJECT")
        # The CAD edges are sharp; a 1.5 mm bevel catches thin highlights that separate the
        # lid, flanges and ports (cheap geometry, unlike the Cycles Bevel shader node).
        bevel = obj.modifiers.new("bevel", "BEVEL")
        bevel.width = 0.0015
        bevel.segments = 2
        bevel.limit_method = "ANGLE"
        bevel.angle_limit = math.radians(40)
        bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
        objs[stl.stem] = obj
    missing = set(MATERIAL_OF) - set(objs)
    if missing:
        raise RuntimeError(f"part STL files missing in {folder}: {sorted(missing)}; run `vld cad`")
    return objs


def bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def node_material(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    return mat, nt, bsdf


def mat_brushed_steel():
    """Stainless steel brushed around the vertical axis: anisotropic reflection with a radial
    tangent plus fine streaks from a noise texture stretched along z."""
    mat, nt, bsdf = node_material("brushed_steel")
    bsdf.inputs["Base Color"].default_value = (0.78, 0.78, 0.80, 1)
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Anisotropic"].default_value = 0.35
    tangent = nt.nodes.new("ShaderNodeTangent")
    tangent.direction_type = "RADIAL"
    tangent.axis = "Z"
    nt.links.new(tangent.outputs["Tangent"], bsdf.inputs["Tangent"])
    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (8.0, 8.0, 900.0)  # streaks change along z only
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.0
    noise.inputs["Detail"].default_value = 6.0
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["To Min"].default_value = 0.07
    ramp.inputs["To Max"].default_value = 0.16
    nt.links.new(coord.outputs["Object"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Value"])
    nt.links.new(ramp.outputs["Result"], bsdf.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.04
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def mat_simple(name, color, metallic, roughness, coat=0.0):
    mat, _, bsdf = node_material(name)
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if coat and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    return mat


def make_materials():
    return {
        "brushed_steel": mat_brushed_steel(),
        "anodised_aluminium": mat_simple("anodised_aluminium", (0.035, 0.04, 0.05), 1.0, 0.38),
        "matte_black": mat_simple("matte_black", (0.018, 0.018, 0.02), 0.0, 0.62, coat=0.15),
        "rubber": mat_simple("rubber", (0.012, 0.012, 0.012), 0.0, 0.88),
    }


HORIZON = (0.86, 0.87, 0.89)


def make_world():
    """Light grey gradient seen by the camera; a dark studio for reflections and fill, so
    polished steel shows contrast (dark body, bright strip highlights) instead of white."""
    world = bpy.data.worlds.new("studio")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    out = nt.nodes["World Output"]
    for n in list(nt.nodes):
        if n != out:
            nt.nodes.remove(n)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (*HORIZON, 1)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.55, 0.58, 0.62, 1)
    cam_bg = nt.nodes.new("ShaderNodeBackground")
    cam_bg.inputs["Strength"].default_value = 1.0
    light_bg = nt.nodes.new("ShaderNodeBackground")
    light_bg.inputs["Color"].default_value = (0.06, 0.062, 0.066, 1)
    light_bg.inputs["Strength"].default_value = 1.0
    path = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(coord.outputs["Window"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Y"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], cam_bg.inputs["Color"])
    nt.links.new(path.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(light_bg.outputs["Background"], mix.inputs[1])
    nt.links.new(cam_bg.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])


def make_floor(z, center):
    """Large disc that fades into the horizon colour, so no floor edge is visible."""
    bpy.ops.mesh.primitive_circle_add(vertices=128, radius=8.0, fill_type="NGON",
                                      location=(center.x, center.y, z))
    floor = bpy.context.active_object
    floor.name = "floor"
    mat, nt, bsdf = node_material("floor")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    length = nt.nodes.new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    fade = nt.nodes.new("ShaderNodeMapRange")
    fade.interpolation_type = "SMOOTHSTEP"
    fade.inputs["From Min"].default_value = 1.2
    fade.inputs["From Max"].default_value = 4.5
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (0.5, 0.51, 0.53, 1)
    mix.inputs["B"].default_value = (*HORIZON, 1)
    nt.links.new(coord.outputs["Object"], length.inputs[0])
    nt.links.new(length.outputs["Value"], fade.inputs["Value"])
    nt.links.new(fade.outputs["Result"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.55
    floor.data.materials.append(mat)
    return floor


def add_area_light(name, location, target, energy, size, size_y=None):
    data = bpy.data.lights.new(name, type="AREA")
    data.energy = energy
    data.shape = "RECTANGLE"
    data.size = size
    data.size_y = size_y or size
    light = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(light)
    light.location = location
    direction = Vector(target) - Vector(location)
    light.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return light


def make_lights(center, radius):
    """Tall strip softboxes (they draw long highlights on the cylinder), a rim light behind
    and a large dim softbox above."""
    c = center
    d = radius * 4.0
    add_area_light("key", (c.x - 0.75 * d, c.y - 0.75 * d, c.z + 0.35 * d), c, 220, 0.35, 1.8)
    add_area_light("fill", (c.x + 0.95 * d, c.y - 0.55 * d, c.z + 0.2 * d), c, 80, 0.5, 1.8)
    add_area_light("rim", (c.x + 0.25 * d, c.y + 1.0 * d, c.z + 0.6 * d), c, 300, 0.3, 1.6)
    add_area_light("top", (c.x, c.y, c.z + 1.2 * d), c, 120, 2.0, 1.2)
    # reflected in the lid as seen from the hero camera: gives the flat top a bright gradient
    add_area_light("back_top", (c.x - 0.55 * d, c.y + 0.65 * d, c.z + 0.75 * d), c, 70, 2.2, 1.2)


def make_camera(center, radius, preset, wide=1.0):
    data = bpy.data.cameras.new("camera")
    data.lens = 70
    data.sensor_width = 36
    cam = bpy.data.objects.new("camera", data)
    bpy.context.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    fov = 2 * math.atan(data.sensor_width / 2 / data.lens) * 9 / 16  # vertical FOV at 16:9
    dist = radius / math.sin(fov / 2) * 1.05 * wide
    directions = {
        "hero": Vector((0.62, -0.72, 0.36)),
        "top": Vector((0.0, -0.02, 1.0)),
        "side": Vector((0.0, -1.0, 0.08)),
    }
    cam.location = center + directions[preset].normalized() * dist
    look = center - cam.location
    cam.rotation_euler = look.to_track_quat("-Z", "Y").to_euler()
    data.clip_end = dist * 10
    return cam


# ---- animation -----------------------------------------------------------------------------------
def turntable(objs, n):
    """Rotate the chamber (not the camera) once around its own vertical axis, so the lights
    stay fixed like a product on a turntable. Frame n + 1 would equal frame 1: seamless loop."""
    pivot = bpy.data.objects.new("turntable", None)
    bpy.context.collection.objects.link(pivot)
    lo, _ = bbox(objs.values())
    pivot.location = (0.0, 0.0, lo.z)  # chamber axis is the CAD z axis through (0, 0)
    bpy.context.view_layer.update()  # matrix_world must hold the new location before parenting
    for o in objs.values():
        o.parent = pivot
        o.matrix_parent_inverse = pivot.matrix_world.inverted()
    pivot.rotation_euler = (0, 0, 0)
    pivot.keyframe_insert("rotation_euler", index=2, frame=1)
    pivot.rotation_euler = (0, 0, 2 * math.pi)
    pivot.keyframe_insert("rotation_euler", index=2, frame=n + 1)
    set_interpolation(pivot, "LINEAR")


def exploded(objs, n):
    """Parts move apart with easing (first third), hold (middle third), reassemble (last)."""
    t_apart, t_hold = 1 + n // 3, 1 + 2 * n // 3
    for name, offset in EXPLODE.items():
        o = objs[name]
        home = o.location.copy()
        far = home + Vector(offset)
        for frame, loc in ((1, home), (t_apart, far), (t_hold, far), (n, home)):
            o.location = loc
            o.keyframe_insert("location", frame=frame)
        set_interpolation(o, "BEZIER")


def set_interpolation(obj, kind):
    action = obj.animation_data.action
    curves = getattr(action, "fcurves", None)
    if curves is None:  # Blender 5 layered actions: curves live in channelbags
        curves = [fc for layer in action.layers for strip in layer.strips
                  for bag in strip.channelbags for fc in bag.fcurves]
    for fc in curves:
        for kp in fc.keyframe_points:
            kp.interpolation = kind
            if kind == "BEZIER":
                kp.easing = "AUTO"
                kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"


# ---- render settings -----------------------------------------------------------------------------
def setup_cycles(device, samples, size, percent):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    cyc = scene.cycles
    cyc.samples = samples
    cyc.use_adaptive_sampling = True
    cyc.adaptive_threshold = 0.01
    cyc.use_denoising = True
    cyc.denoiser = "OPENIMAGEDENOISE"
    cyc.max_bounces = 8
    cyc.glossy_bounces = 6
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = percent
    scene.render.fps = FPS
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    used = "CPU"
    if device.upper() != "CPU":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        try:
            prefs.compute_device_type = device.upper()
            if hasattr(prefs, "refresh_devices"):
                prefs.refresh_devices()
            else:
                prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == device.upper()]
            for d in prefs.devices:
                d.use = d in gpus
            if gpus:
                cyc.device = "GPU"
                used = f"{device.upper()} ({', '.join(d.name for d in gpus)})"
        except TypeError:  # device type not available in this Blender build
            pass
        if used == "CPU":
            print(f"VLD_WARNING no {device} device found, rendering on CPU", flush=True)
    print(f"VLD_DEVICE {used}", flush=True)
    print(f"VLD_SETTINGS resolution={size[0]}x{size[1]} samples={samples} percent={percent}",
          flush=True)
    return used


def main():
    args = parse_args()
    (width, height), n_frames, samples = MODES[args.mode]
    if args.resolution:
        width, height = (int(v) for v in args.resolution.lower().split("x"))
    if args.length and args.mode != "hero":
        n_frames = args.length
    clear_scene()
    objs = import_parts(args.parts)
    mats = make_materials()
    for name, obj in objs.items():
        obj.data.materials.clear()
        obj.data.materials.append(mats[MATERIAL_OF.get(name, "brushed_steel")])
    lo, hi = bbox(objs.values())
    floor_z = lo.z
    if args.mode == "exploded":  # frame the fully exploded state, not the assembly
        for name, offset in EXPLODE.items():
            objs[name].location += Vector(offset)
        bpy.context.view_layer.update()
        lo2, hi2 = bbox(objs.values())
        for name, offset in EXPLODE.items():
            objs[name].location -= Vector(offset)
        bpy.context.view_layer.update()
        lo = Vector(map(min, lo, lo2))
        hi = Vector(map(max, hi, hi2))
    center = (lo + hi) / 2
    radius = (hi - lo).length / 2
    make_world()
    make_floor(floor_z, center)
    make_lights(center, radius)
    wide = {"hero": 0.78, "turntable": 0.9, "exploded": 0.82}[args.mode]
    make_camera(center, radius, args.camera, wide)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, n_frames
    if args.mode == "turntable":
        turntable(objs, n_frames)
    elif args.mode == "exploded":
        exploded(objs, n_frames)
    setup_cycles(args.cycles_device, args.samples or samples, (width, height), args.percent)
    if args.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(args.save_blend).resolve()))

    first, last = 1, n_frames
    if args.frames:
        a, _, b = args.frames.partition("-")
        first, last = int(a), int(b or a)
    if not 1 <= first <= last <= n_frames:
        raise SystemExit(f"--frames {args.frames} outside 1-{n_frames}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        name = f"hero_{args.camera}.png" if args.mode == "hero" else f"frame_{frame:04d}.png"
        path = out / name
        if args.resume and path.is_file():
            continue
        tmp = out / f".{name}.part.png"  # never leave a half-written frame for Syncthing
        scene.render.filepath = str(tmp)
        t0 = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        tmp.replace(path)
        print(f"VLD_FRAME {frame} {time.perf_counter() - t0:.3f} {path}", flush=True)
    print("VLD_RENDER_OK", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as err:  # noqa: BLE001 - report and exit non-zero for the wrapper
        import traceback

        traceback.print_exc()
        print(f"VLD_RENDER_FAILED {err}", flush=True)
        sys.exit(1)
