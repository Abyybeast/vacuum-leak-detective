"""Blender scenes of the explainer video (Cycles), one per `source: "blender"` scene in
video/timeline.json.

Run headless:  blender -b -P video/blender/scenes.py -- --scene hook_gauge --parts DIR --out DIR
Normally started by `uv run vld video blender`, which also times the frames.

The chamber parts come from cad/out/parts with the materials, world, floor and lights of
render/blender_scene.py; props.py adds the video-only props (cut-away, gas molecules, turbo
pump, seal, fixture, leak detector). Frames follow the same protocol as blender_scene.py:
frame_NNNN.png, one `VLD_FRAME <n> <seconds> <path>` line per frame, `VLD_RENDER_OK` at the end.
"""

import argparse
import json
import math
import random
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "render")]
import blender_scene as base  # noqa: E402
import props  # noqa: E402
from props import MM, smooth, v  # noqa: E402

TIMELINE = json.loads((ROOT / "video" / "timeline.json").read_text(encoding="utf-8"))
FRAMES = {s["id"]: s["frames"] for sec in TIMELINE["sections"] for s in sec["scenes"]
          if s["source"] == "blender"}
SIZE = (TIMELINE["width"], TIMELINE["height"])
SAMPLES = 64


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(prog="scenes.py")
    ap.add_argument("--scene", choices=sorted(FRAMES), required=True)
    ap.add_argument("--parts", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", default=None, help="range A-B (1-based), default all")
    ap.add_argument("--cycles-device", default="CPU")
    ap.add_argument("--samples", type=int, default=None)
    ap.add_argument("--percent", type=int, default=100)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--gas-scale", type=float, default=0.5,
                    help="log10(p_fault / p_normal) at the end of pump-down (from vld)")
    ap.add_argument("--save-blend", default=None)
    return ap.parse_args(argv)


# ---- common set-up -------------------------------------------------------------------------------
class Stage:
    """Chamber, studio and the props a scene adds; `updates` run before every frame."""

    def __init__(self, parts, cutaway, turbo_speed=0.12, extra_cut=None):
        base.clear_scene()
        self.objs = base.import_parts(parts)
        self.mats = base.make_materials()
        for name, obj in self.objs.items():
            obj.data.materials.clear()
            obj.data.materials.append(self.mats[base.MATERIAL_OF.get(name, "brushed_steel")])
        self.section = props.plain_material("section", (0.56, 0.57, 0.6), roughness=0.62)
        self.updates = []
        self.turbo = props.Turbo(self.mats, self.section, speed=turbo_speed, window=cutaway)
        self.updates.append(self.turbo.update)
        if cutaway:
            props.chamber_cutaway(self.objs, self.section,
                                  extra=[self.objs["feet"], *(extra_cut or [])])
        lo, hi = base.bbox([o for o in self.objs.values()] + self.turbo.parts)
        self.floor_z = lo.z
        self.center = (lo + hi) / 2
        self.radius = (hi - lo).length / 2
        base.make_world()
        base.make_floor(lo.z, self.center)
        base.make_lights(self.center, self.radius)
        if cutaway:  # light the inside of the cut-away
            base.add_area_light("inside", v(150, -650, 380), v(0, 0, 150), 60, 0.6, 0.6)

    def camera(self, target, direction, dist, lens=50):
        data = bpy.data.cameras.new("camera")
        data.lens = lens
        data.sensor_width = 36
        cam = bpy.data.objects.new("camera", data)
        bpy.context.collection.objects.link(cam)
        bpy.context.scene.camera = cam
        self.cam = cam
        self.aim(target, direction, dist)
        return cam

    def aim(self, target, direction, dist):
        target = Vector(target) * MM
        self.cam.location = target + Vector(direction).normalized() * dist
        self.cam.rotation_euler = (target - self.cam.location).to_track_quat("-Z", "Y").to_euler()

    def gas(self, *args, **kw):
        g = props.Gas(*args, **kw)
        self.updates.append(g.update)
        return g


CUT_VIEW = dict(target=(150, -20, 170), direction=(0.42, -0.84, 0.40), dist=1.55)


def n_fault(gas_scale, base_n=70):
    """Molecules of the fault's own gas: more when the fault raises the end pressure more
    (gas_scale = log10 of the end-pressure ratio from the simulator, passed in by vld)."""
    return int(round(base_n * (1 + 2 * max(gas_scale, 0.0))))


# ---- scenes --------------------------------------------------------------------------------------
def hook_gauge(args, n):
    """Whole chamber; the camera moves in on the gauge whose bar meter falls and then stalls."""
    st = Stage(args.parts, cutaway=False)
    bar = props.GaugeBar()
    st.camera((60, -80, 230), (0.62, -0.72, 0.36), 2.3, lens=50)
    start_t, start_d = Vector((60, -80, 230)), Vector((0.62, -0.72, 0.36))
    end_t, end_d = Vector((0, -361, 300)), Vector((0.32, -1.0, 0.22))

    def update(f):
        k = smooth((f - 30) / (n - 90))
        st.aim(start_t.lerp(end_t, k), start_d.lerp(end_d, k), 2.3 + (0.62 - 2.3) * k)
        fall = smooth(f / (0.5 * n))  # pump-down: 10 segments -> 4, then it stalls
        lit = max(4, round(10 - 6 * fall))
        bar.update(f, lit, blink=f > 0.55 * n)
    st.updates.append(update)
    return st


def cause_real_leak(args, n):
    st = Stage(args.parts, cutaway=True)
    ring = props.oring(st.mats["rubber"])
    props.cut([ring], (35, -260, -30), (259, -4, 440), st.section, "ring_cutter")
    props.leak_glow()
    st.gas("residual", props.RESIDUAL, 60, props.residual_source, seed=1)
    st.gas("leak_air", props.LEAK_AIR, n_fault(args.gas_scale), props.leak_source,
           period=(110, 170), seed=2)
    st.camera(**CUT_VIEW)
    return st


def cause_outgassing(args, n):
    st = Stage(args.parts, cutaway=True)
    st.gas("residual", props.RESIDUAL, 40, props.residual_source, seed=1)
    st.gas("wall_gas", props.WALL_GAS, n_fault(args.gas_scale, 90), props.wall_source,
           period=(150, 260), seed=3)
    st.camera(**CUT_VIEW)
    return st


def cause_virtual_leak(args, n):
    rng = random.Random(4)
    st = Stage(args.parts, cutaway=True)
    parts, pocket, vent = props.screw_fixture(st.mats, st.section)
    props.cut(parts, (35, -260, -30), (259, -4, 440), st.section, "fixture_cutter")
    st.gas("residual", props.RESIDUAL, 50, props.residual_source, seed=1)

    def from_screw(r, i):
        return (vent.x + r.uniform(-8, 8), vent.y + r.uniform(-8, 8), vent.z)
    trapped = st.gas("trapped", props.TRAPPED, n_fault(args.gas_scale), from_screw,
                     period=(120, 200), rng=rng)
    glow = pocket.data.materials[0].node_tree.nodes["Principled BSDF"]

    def update(f):  # the pocket empties: fewer molecules and a dimmer pocket over time
        left = 1 - 0.75 * smooth(f / n)
        trapped.amount = left
        glow.inputs["Emission Strength"].default_value = 3 * left
    st.updates.append(update)
    st.camera(target=(140, -10, 110), direction=(0.42, -0.84, 0.40), dist=1.25)
    return st


def cause_degraded_pump(args, n):
    st = Stage(args.parts, cutaway=True, turbo_speed=0.03)
    st.gas("residual", props.RESIDUAL, 60 + n_fault(args.gas_scale, 50), props.residual_source,
           period=(260, 420), seed=1)
    st.camera(target=(260, -20, 190), direction=(0.42, -0.84, 0.40), dist=1.55)
    return st


def cause_restriction(args, n):
    st = Stage(args.parts, cutaway=True)
    st.objs["pump_pipe"].hide_render = True
    props.pinched_spool(st.mats["brushed_steel"])
    st.gas("residual", props.RESIDUAL, 60 + n_fault(args.gas_scale, 50), props.residual_source,
           period=(260, 420), seed=1, pipe_slow=2.5)
    st.camera(target=(280, -20, 200), direction=(0.30, -0.88, 0.37), dist=1.35)
    return st


DETECT_VIEW = dict(target=(-60, -300, 230), direction=(0.15, -0.92, 0.45), dist=2.1)


def case_leak_check(args, n):
    """A helium sniffer moves along the lid seal; detector and wand lamps flash at the leak."""
    st = Stage(args.parts, cutaway=False)
    det = props.LeakDetector(st.floor_z / MM)
    a0, a1 = math.radians(-25), props.LEAK_ANGLE
    t_arrive = int(0.6 * n)

    def update(f):
        a = a0 + (a1 - a0) * smooth(f / t_arrive)
        det.update(a, alarm=f >= t_arrive - 4, frame=f)
    st.updates.append(update)
    st.camera(**DETECT_VIEW)
    return st


def case_fix(args, n):
    """Lid up, the old O-ring out, a new one in, lid down."""
    st = Stage(args.parts, cutaway=False)
    old = props.oring(st.mats["rubber"], "old_oring")
    nick = props.leak_glow(strength=6)
    new = props.oring(props.plain_material("new_oring", (0.02, 0.02, 0.022), roughness=0.28,
                                           coat=0.6), "new_oring")
    lid = st.objs["lid"]
    lid_home, old_home, nick_home = lid.location.copy(), old.location.copy(), nick.location.copy()
    up = Vector((0, 0, 0.26))
    away = Vector((-0.75, -0.35, 0.10))
    above = Vector((0, 0, 0.18))
    t1, t2, t3, t4 = (int(n * k) for k in (0.25, 0.5, 0.72, 0.92))

    def update(f):
        lid.location = lid_home + up * (smooth(f / t1) - smooth((f - t3) / (t4 - t3)))
        k_out = smooth((f - t1) / (t2 - t1))
        old.location = old_home + Vector((0, 0, 0.05)) * min(k_out * 3, 1) + away * k_out
        nick.location = nick_home + (old.location - old_home)
        old.hide_render = nick.hide_render = f > t2
        k_in = smooth((f - (t1 + t2) / 2) / ((t2 + t3) / 2 - (t1 + t2) / 2))
        new.location = old_home + above * (1 - k_in)
        new.hide_render = f < (t1 + t2) / 2
    st.updates.append(update)
    st.camera(target=(-20, -60, 400), direction=(0.15, -0.90, 0.45), dist=2.0)
    return st


BUILDERS = {
    "hook_gauge": hook_gauge,
    "cause_real_leak": cause_real_leak,
    "cause_outgassing": cause_outgassing,
    "cause_virtual_leak": cause_virtual_leak,
    "cause_degraded_pump": cause_degraded_pump,
    "cause_restriction": cause_restriction,
    "case_leak_check": case_leak_check,
    "case_fix": case_fix,
}


def main():
    args = parse_args()
    n = FRAMES[args.scene]
    st = BUILDERS[args.scene](args, n)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, n
    base.setup_cycles(args.cycles_device, args.samples or SAMPLES, SIZE, args.percent)
    first, last = 1, n
    if args.frames:
        a, _, b = args.frames.partition("-")
        first, last = int(a), int(b or a)
    if not 1 <= first <= last <= n:
        raise SystemExit(f"--frames {args.frames} outside 1-{n} for {args.scene}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.save_blend:
        for upd in st.updates:
            upd(first)
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(args.save_blend).resolve()))
    for frame in range(first, last + 1):
        path = out / f"frame_{frame:04d}.png"
        if args.resume and path.is_file():
            continue
        scene.frame_set(frame)
        for upd in st.updates:
            upd(frame)
        tmp = out / f".{path.name}.part.png"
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
