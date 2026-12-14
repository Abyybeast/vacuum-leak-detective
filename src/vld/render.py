"""Run the Blender scene (render/blender_scene.py) headless and time every frame.

Blender is an external program, found through VLD_BLENDER in .env; the Cycles device comes
from VLD_CYCLES_DEVICE (OPTIX on the laptop, METAL on the Mac mini) unless given. The scene
script prints one `VLD_FRAME <n> <seconds> <path>` line per finished frame, which is how the
wrapper reports time per frame while Blender is still running.
"""

import os
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "render" / "blender_scene.py"
DEFAULT_PARTS = ROOT / "cad" / "out" / "parts"
FRAME_COUNT = {"hero": 1, "turntable": 120, "exploded": 120}  # same as MODES in the script


def frame_count(mode: str, length: int | None) -> int:
    """Frames in an animation: the mode default, or `length` (the hero still is always 1)."""
    return 1 if mode == "hero" else (length or FRAME_COUNT[mode])


def default_parts() -> Path:
    """cad/out/parts if `vld cad` ran on this machine, else the copy that `vld cad` put in the
    synced results folder ($VLD_RESULTS_DIR/cad/parts), so the Mac renders without FreeCAD."""
    if (DEFAULT_PARTS / "body.stl").is_file():
        return DEFAULT_PARTS
    results = os.environ.get("VLD_RESULTS_DIR")
    synced = Path(results).expanduser() / "cad" / "parts" if results else None
    return synced if synced and (synced / "body.stl").is_file() else DEFAULT_PARTS


class RenderError(RuntimeError):
    """Blender is missing, the arguments are wrong, or the render failed."""


@dataclass
class Frame:
    number: int
    seconds: float
    path: Path


@dataclass
class RenderResult:
    mode: str
    device: str = "unknown"
    resolution: str = "?"
    samples: int = 0
    frames: list[Frame] = field(default_factory=list)
    wall_seconds: float = 0.0

    @property
    def sec_per_frame(self) -> float:
        """Mean render time per frame; skips the first frame when there are more, because it
        includes the GPU kernel compile (MACHINE_PLAN.md, split-render protocol step 1)."""
        times = [f.seconds for f in self.frames]
        if len(times) > 1:
            times = times[1:]
        return sum(times) / len(times) if times else 0.0


def blender() -> Path:
    value = os.environ.get("VLD_BLENDER")
    if not value:
        raise RenderError("VLD_BLENDER is not set. Install Blender and put the full path of "
                          "its executable in .env; see SETUP.md.")
    path = Path(value)
    if not path.is_file():
        raise RenderError(f"VLD_BLENDER points to {path}, which does not exist.")
    return path


def parse_frames(spec: str | None, n: int) -> tuple[int, int]:
    """'A-B' or 'A' (1-based, inclusive) -> (A, B); None -> all n frames."""
    if spec is None:
        return 1, n
    a, _, b = spec.partition("-")
    try:
        first, last = int(a), int(b or a)
    except ValueError as err:
        raise RenderError(f"--frames must look like 1-60, got {spec!r}") from err
    if not 1 <= first <= last <= n:
        raise RenderError(f"--frames {spec} is outside 1-{n}")
    return first, last


def missing_frames(out: str | Path, first: int, last: int) -> list[int]:
    """Frame numbers in first..last without a finished frame_NNNN.png in `out` (a frame
    that was interrupted only has a hidden .part file, so it counts as missing)."""
    out = Path(out)
    return [n for n in range(first, last + 1) if not (out / f"frame_{n:04d}.png").is_file()]


def default_out(mode: str) -> Path:
    results = os.environ.get("VLD_RESULTS_DIR")
    if not results:
        raise RenderError("VLD_RESULTS_DIR is not set; pass --out or set it in .env.")
    return Path(results).expanduser() / "renders" / mode


def run(mode: str, out: str | Path, frames: str | None = None, device: str | None = None,
        samples: int | None = None, percent: int = 100, camera: str = "hero",
        parts: str | Path | None = None, resolution: str | None = None,
        length: int | None = None, resume: bool = False, timeout: float | None = None,
        on_frame: Callable[[Frame], None] | None = None) -> RenderResult:
    """Render `frames` of `mode` into `out`, calling on_frame after each finished frame."""
    if mode not in FRAME_COUNT:
        raise RenderError(f"unknown mode {mode!r}; use one of {sorted(FRAME_COUNT)}")
    first, last = parse_frames(frames, frame_count(mode, length))
    parts = Path(parts) if parts else default_parts()
    if not (parts / "body.stl").is_file():
        raise RenderError(f"no part STL files in {parts}: run `vld cad` first")
    device = (device or os.environ.get("VLD_CYCLES_DEVICE") or "CPU").upper()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cmd = [str(blender()), "-b", "--factory-startup", "-P", str(SCRIPT), "--",
           "--mode", mode, "--parts", str(parts), "--out", str(out),
           "--frames", f"{first}-{last}", "--cycles-device", device, "--camera", camera,
           "--percent", str(percent)]
    if samples:
        cmd += ["--samples", str(samples)]
    if resume:
        cmd += ["--resume"]
    if resolution:
        cmd += ["--resolution", resolution]
    if length and mode != "hero":
        cmd += ["--length", str(length)]
    return _execute(cmd, out, first, last, mode, timeout, on_frame)


def run_script(script: str | Path, scene: str, out: str | Path, frames: str | None = None,
               device: str | None = None, samples: int | None = None, percent: int = 100,
               resume: bool = False, parts: str | Path | None = None,
               extra: list[str] | None = None, timeout: float | None = None,
               on_frame: Callable[[Frame], None] | None = None) -> RenderResult:
    """Render `frames` of one scene of another Blender script (the explainer video scenes in
    video/blender/scenes.py) with the same frame protocol as `run`. The script itself knows
    the scene's length and rejects a range outside it."""
    script = Path(script)
    if not script.is_file():
        raise RenderError(f"no Blender script {script}")
    parts = Path(parts) if parts else default_parts()
    if not (parts / "body.stl").is_file():
        raise RenderError(f"no part STL files in {parts}: run `vld cad` first")
    device = (device or os.environ.get("VLD_CYCLES_DEVICE") or "CPU").upper()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cmd = [str(blender()), "-b", "--factory-startup", "-P", str(script), "--",
           "--scene", scene, "--parts", str(parts), "--out", str(out),
           "--cycles-device", device, "--percent", str(percent)]
    first = last = 0
    if frames:
        first, last = parse_frames(frames, 10**6)
        cmd += ["--frames", f"{first}-{last}"]
    if samples:
        cmd += ["--samples", str(samples)]
    if resume:
        cmd += ["--resume"]
    cmd += list(extra or [])
    return _execute(cmd, out, first, last, scene, timeout, on_frame)


def _execute(cmd: list[str], out: Path, first: int, last: int, name: str,
             timeout: float | None, on_frame: Callable[[Frame], None] | None) -> RenderResult:
    """Run Blender, collect the VLD_* protocol lines and keep the log next to the frames."""
    res = RenderResult(mode=name)
    log = []
    t0 = time.perf_counter()
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                          errors="replace") as proc:
        for line in proc.stdout:
            log.append(line)
            if line.startswith("VLD_DEVICE "):
                res.device = line.split(" ", 1)[1].strip()
            elif line.startswith("VLD_SETTINGS "):
                kv = dict(item.split("=", 1) for item in line.split()[1:])
                res.resolution, res.samples = kv["resolution"], int(kv["samples"])
            elif line.startswith("VLD_FRAME "):
                _, n, sec, path = line.rstrip("\n").split(" ", 3)
                frame = Frame(int(n), float(sec), Path(path))
                res.frames.append(frame)
                if on_frame:
                    on_frame(frame)
        proc.wait(timeout=timeout)
    res.wall_seconds = time.perf_counter() - t0
    (out / f"blender_log_{first:04d}-{last:04d}.txt").write_text("".join(log), encoding="utf-8")
    if proc.returncode != 0 or not any(line.startswith("VLD_RENDER_OK") for line in log):
        tail = "".join(line for line in log if "Fra:" not in line)[-2000:]
        raise RenderError(f"Blender failed (exit {proc.returncode}). Log tail:\n{tail}")
    return res


def handoff_dir() -> Path | None:
    """The synced handoff folder: VLD_HANDOFF_DIR, else three levels above VLD_RESULTS_DIR
    (handoff/projects/vacuum-leak-detective/results)."""
    if os.environ.get("VLD_HANDOFF_DIR"):
        return Path(os.environ["VLD_HANDOFF_DIR"]).expanduser()
    results = os.environ.get("VLD_RESULTS_DIR")
    return Path(results).expanduser().parents[2] if results else None


def append_benchmark(md: str | Path, cells: list[str],
                     section: str = "## Render benchmark (Blender)") -> None:
    """Append one row to the markdown table under `section`, after its last row."""
    md = Path(md)
    lines = md.read_text(encoding="utf-8").splitlines()
    try:
        start = lines.index(section)
    except ValueError as err:
        raise RenderError(f"{md} has no '{section}' table") from err
    i = start + 1
    while i < len(lines) and not lines[i].startswith("|"):
        i += 1
    while i < len(lines) and lines[i].startswith("|"):
        i += 1
    lines.insert(i, "| " + " | ".join(cells) + " |")
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
