"""Command line entry point (`vld`)."""

import os
import platform
import sys
from pathlib import Path

import typer
from dotenv import find_dotenv, load_dotenv

from vld.resources import auto_workers, total_ram_bytes

app = typer.Typer(help="Vacuum Leak Detective", no_args_is_help=True)


def resolve_dir(var: str) -> Path | None:
    """Return the absolute path stored in environment variable `var`, or None if unset."""
    value = os.getenv(var)
    return Path(value).expanduser().resolve() if value else None


@app.callback()
def main() -> None:
    """Load .env (searched from the current directory upwards) before any command."""
    # Variables already set in the shell win over .env (override=False).
    load_dotenv(find_dotenv(usecwd=True), override=False)


@app.command()
def info() -> None:
    """Print machine, Python and path information."""
    typer.echo(f"machine     : {os.getenv('VLD_MACHINE', 'unset')}")
    typer.echo(f"platform    : {platform.platform()}")
    typer.echo(f"python      : {sys.version.split()[0]}")
    typer.echo(f"cpu count   : {os.cpu_count()}")
    ram = total_ram_bytes()
    typer.echo(f"ram         : {ram / 1024**3:.1f} GB" if ram else "ram         : unknown")
    typer.echo(f"auto workers: {auto_workers()}")
    for label, var in (("data dir", "VLD_DATA_DIR"), ("results dir", "VLD_RESULTS_DIR")):
        path = resolve_dir(var)
        if path is None:
            typer.echo(f"{label:<12}: unset ({var})")
        else:
            status = "exists" if path.is_dir() else "MISSING"
            typer.echo(f"{label:<12}: {path} [{status}]")


@app.command("plot-pumpdown")
def plot_pumpdown_cmd(
    minutes: float = typer.Option(60.0, help="Pump-down duration [min]"),
    unit: str = typer.Option("Torr", help="Pressure unit: Torr or Pa"),
    geometry: Path = typer.Option(None, help="Chamber geometry JSON (default: ChamberGeometry)"),
) -> None:
    """Simulate the default 50 L chamber and save figures/pumpdown_normal.png."""
    import matplotlib

    matplotlib.use("Agg")
    from vld import plotting, simulate

    results = resolve_dir("VLD_RESULTS_DIR")
    if results is None:
        raise typer.BadParameter("VLD_RESULTS_DIR is not set (see .env)")
    out = results / "figures" / "pumpdown_normal.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    from vld.chamber import ChamberGeometry

    geom = ChamberGeometry.load(geometry) if geometry else ChamberGeometry()
    res = simulate.pumpdown(simulate.default_system(geom), t_end=minutes * 60)
    plotting.plot_pumpdown(res, unit=unit).savefig(out)
    typer.echo(f"crossover   : {res.t_cross / 60:.1f} min")
    t3 = res.time_to(1e-3)
    typer.echo(f"1e-3 Pa at  : {t3 / 60:.1f} min" if t3 else "1e-3 Pa     : not reached")
    typer.echo(f"saved       : {out}")


@app.command()
def generate(
    n: int = typer.Option(..., help="Number of scenarios"),
    out: Path = typer.Option(..., help="Output folder (must be new or empty)"),
    seed: int = typer.Option(0, help="Random seed; (seed, n) fixes the dataset"),
    workers: str = typer.Option("auto", help="'auto' or a number of processes"),
    chunk_size: int | None = typer.Option(None, help="Scenarios per Parquet file"),
) -> None:
    """Generate simulated chambers (Parquet chunks + manifest.json)."""
    from vld import generate as gen

    manifest = gen.generate(n=n, seed=seed, out=out, workers=workers, chunk_size=chunk_size)
    typer.echo(f"scenarios   : {manifest['n']} ({manifest['workers']} workers)")
    typer.echo(f"duration    : {manifest['duration_s']:.1f} s "
               f"({manifest['scenarios_per_s']} scenarios/s)")
    typer.echo(f"saved       : {out}")


@app.command("plot-examples")
def plot_examples_cmd(
    data: Path = typer.Option(..., help="Folder written by `vld generate`"),
    per_class: int = typer.Option(3, help="Example curves per class"),
    unit: str = typer.Option("Torr", help="Pressure unit: Torr or Pa"),
) -> None:
    """Grid of example pump-down and RoR curves per class -> figures/examples_<run>.png."""
    import matplotlib

    matplotlib.use("Agg")
    from vld import generate as gen
    from vld import plotting

    results = resolve_dir("VLD_RESULTS_DIR")
    if results is None:
        raise typer.BadParameter("VLD_RESULTS_DIR is not set (see .env)")
    df, manifest = gen.load(data)
    out = results / "figures" / f"examples_{Path(data).name}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    plotting.plot_examples(df, manifest, per_class=per_class, unit=unit).savefig(out)
    typer.echo(f"saved       : {out}")


@app.command()
def diagnose(
    data: Path = typer.Option(..., help="Folder written by `vld generate`"),
    out: Path = typer.Option(..., help="Results folder for report, figures and model"),
    seed: int = typer.Option(0, help="Seed for the train/validation/test split and model"),
) -> None:
    """Rule baseline vs ML classifier: metrics, confusion matrices, report, saved model."""
    from vld import diagnose as diag

    m = diag.run(data, out, seed=seed)
    for name, key in (("Rule baseline", "rules"), ("Gradient boosting", "ml")):
        typer.echo(f"{name:<18}: accuracy {100 * m[key]['accuracy']:.1f} %, "
                   f"macro-F1 {m[key]['macro_f1']:.3f}")
    typer.echo(f"report      : {Path(out) / 'report.md'}")


@app.command("export-demo")
def export_demo_cmd(
    results: Path = typer.Option(..., help="Results folder of `vld diagnose` (metrics.json)"),
    demo: Path = typer.Option(Path("demo"), help="Demo folder to write into"),
) -> None:
    """Write demo/golden/*.json and demo/rules_limits.js from a diagnosis run."""
    import json

    from vld import export_demo

    metrics = json.loads((Path(results) / "metrics.json").read_text(encoding="utf-8"))
    for path in export_demo.export(demo, metrics["rules"]["limits"]):
        typer.echo(f"golden      : {path}")
    typer.echo(f"rule limits : {Path(demo) / 'rules_limits.js'} (from {results})")


@app.command("portfolio")
def portfolio_cmd(
    results: Path = typer.Option(None, help="Diagnosis results folder (default: "
                                 "$VLD_RESULTS_DIR/full-10k)"),
    media: Path = typer.Option(Path("docs/media"), help="Where the README assets go"),
    unit: str = typer.Option("Torr", help="Pressure unit of the headline figure"),
) -> None:
    """README assets: headline figure, curated media and numbers.json (from results files)."""
    import json

    import matplotlib

    matplotlib.use("Agg")
    from vld import plotting, portfolio, render

    res_dir = resolve_dir("VLD_RESULTS_DIR")
    if res_dir is None:
        raise typer.BadParameter("VLD_RESULTS_DIR is not set (see .env)")
    results = results or res_dir / "full-10k"
    handoff = render.handoff_dir()
    md = handoff / "machines.md" if handoff else None
    if md is None or not md.is_file():
        raise typer.BadParameter(f"machines.md not found ({md})")

    media.mkdir(parents=True, exist_ok=True)
    case = portfolio.headline_case()
    plotting.plot_headline(case, unit=unit).savefig(media / "headline.png")
    typer.echo(f"figure      : {media / 'headline.png'}")
    for path in portfolio.copy_media(res_dir, Path("cad/out"), media):
        typer.echo(f"copied      : {path}")
    metrics = json.loads((results / "metrics.json").read_text(encoding="utf-8"))
    numbers = portfolio.collect(metrics, md.read_text(encoding="utf-8"), case)
    portfolio.write_numbers(numbers, media / "numbers.json")
    typer.echo(f"numbers     : {media / 'numbers.json'}")
    for key, value in numbers["readme"].items():
        typer.echo(f"  {key:<16}: {value}")


@app.command("cad")
def cad_cmd(
    geometry: Path = typer.Option(
        None, help="Geometry JSON to build from (default: ChamberGeometry defaults)"),
    out: Path = typer.Option(None, help="Output folder (default: cad/out)"),
) -> None:
    """Build the FreeCAD chamber (FCStd, STEP, STL, part STLs) and check the cavity volume."""
    from vld import cad
    from vld.chamber import ChamberGeometry

    geom = ChamberGeometry.load(geometry) if geometry else ChamberGeometry()
    out = out or cad.DEFAULT_OUT
    try:
        res = cad.run(geom, cad.DEFAULT_GEOMETRY, out)
    except cad.CadError as err:
        typer.echo(f"error: {err}", err=True)
        raise typer.Exit(1) from err
    typer.echo(f"geometry        : {cad.DEFAULT_GEOMETRY}")
    typer.echo(f"analytic volume : {res['analytic_mm3'] / 1e6:.4f} L")
    typer.echo(f"FreeCAD shape   : {res['shape_mm3'] / 1e6:.4f} L "
               f"({res['shape_rel_error'] * 100:+.4f} %)")
    if res["stl_mm3"] is None:
        typer.echo("cavity.stl      : not checked (run `uv sync --group cad` for trimesh)")
    else:
        typer.echo(f"cavity.stl      : {res['stl_mm3'] / 1e6:.4f} L "
                   f"({res['stl_rel_error'] * 100:+.4f} %)")
    typer.echo(f"output          : {res['out']} (chamber.FCStd, chamber.step, chamber.stl, "
               "cavity.stl, parts/)")
    results = resolve_dir("VLD_RESULTS_DIR")
    if results:
        typer.echo(f"synced parts    : {cad.publish_parts(res['out'], results)} (for the Mac)")


@app.command("drawing")
def drawing_cmd(
    out: Path = typer.Option(None, help="Folder holding chamber.FCStd (default: cad/out)"),
) -> None:
    """Make the A3 technical drawing (PDF + SVG) with FreeCAD TechDraw. Laptop only: opens the
    FreeCAD GUI for about 20 s. Run `vld cad` first."""
    from vld import cad

    out = out or cad.DEFAULT_OUT
    try:
        report = cad.drawing(cad.DEFAULT_GEOMETRY, out)
    except cad.CadError as err:
        typer.echo(f"error: {err}", err=True)
        raise typer.Exit(1) from err
    for d in report["dimensions"]:
        typer.echo(f"  {d['name']:<15} {d['measured_mm']:8.1f} mm (geometry.json "
                   f"{d['expected_mm']:.1f})")
    typer.echo(f"drawing : {Path(out) / 'chamber_drawing.pdf'} and .svg "
               f"(scale {report['scale']}, {report['projection']} projection)")


@app.command("render")
def render_cmd(
    mode: str = typer.Option("hero", help="hero (3840x2160 still), turntable or exploded"),
    frames: str = typer.Option(None, help="frame range A-B, e.g. 1-60 (default: all)"),
    device: str = typer.Option(None, help="OPTIX, CUDA, METAL or CPU (default: "
                               "VLD_CYCLES_DEVICE)"),
    camera: str = typer.Option("hero", help="camera preset: hero, top or side"),
    samples: int = typer.Option(None, help="override the mode's sample count"),
    percent: int = typer.Option(100, help="resolution percentage (quick tests)"),
    resolution: str = typer.Option(None, help="override the mode's size, e.g. 2560x1440"),
    length: int = typer.Option(None, help="animation length in frames (default 120)"),
    resume: bool = typer.Option(False, help="skip frames that already exist in the output"),
    parts: Path = typer.Option(None, help="folder of part STL files (default: cad/out/parts)"),
    out: Path = typer.Option(None, help="output folder (default: $VLD_RESULTS_DIR/renders/"
                             "<mode>)"),
    log_benchmark: bool = typer.Option(False, help="append a row to handoff/machines.md"),
) -> None:
    """Render the chamber with Blender Cycles; prints time per frame and total time."""
    import datetime

    from vld import render

    try:
        out = out or render.default_out(mode)
        res = render.run(
            mode, out, frames=frames, device=device, samples=samples, percent=percent,
            camera=camera, parts=parts, resolution=resolution, length=length, resume=resume,
            on_frame=lambda f: typer.echo(f"frame {f.number:4d}: {f.seconds:7.2f} s  {f.path}"),
        )
    except render.RenderError as err:
        typer.echo(f"error: {err}", err=True)
        raise typer.Exit(1) from err
    n = len(res.frames)
    if n == 0:
        typer.echo("nothing to render: every frame in the range already exists (--resume)")
        return
    typer.echo(f"device     : {res.device}")
    typer.echo(f"frames     : {n} at {res.resolution} ({percent} %), {res.samples} samples")
    typer.echo(f"sec/frame  : {res.sec_per_frame:.2f} s"
               + (" (first frame excluded: kernel compile)" if n > 1 else ""))
    typer.echo(f"total      : {res.wall_seconds:.1f} s wall-clock (incl. Blender start-up)")
    if log_benchmark:
        handoff = render.handoff_dir()
        md = handoff / "machines.md" if handoff else None
        if md is None or not md.is_file():
            typer.echo(f"warning: machines.md not found ({md}); benchmark not logged", err=True)
            return
        first = res.frames[0].number
        resolution = res.resolution + ("" if percent == 100 else f" @{percent}%")
        render.append_benchmark(md, [
            datetime.date.today().isoformat(), "chamber", mode,
            os.getenv("VLD_MACHINE", platform.node()), res.device.split(" (")[0], resolution,
            str(res.samples), f"{first}-{res.frames[-1].number}", f"{res.sec_per_frame:.2f}",
            f"{res.wall_seconds:.0f} s", f"first frame {res.frames[0].seconds:.1f} s; {res.device}",
        ])
        typer.echo(f"benchmark  : row appended to {md}")


video_app = typer.Typer(help="Explainer video assets (see video/README.md)", no_args_is_help=True)
app.add_typer(video_app, name="video")
VIDEO_DIR = Path("video")
VIDEO_BUILD = VIDEO_DIR / "build"


@video_app.command("numbers")
def video_numbers_cmd(
    results: Path = typer.Option(None, help="Diagnosis run with model.joblib and metrics.json "
                                 "(default: $VLD_RESULTS_DIR/full-10k)"),
) -> None:
    """Case-study diagnosis and other video numbers -> video/build/video_numbers.json."""
    import json

    from vld.video import case

    res_dir = resolve_dir("VLD_RESULTS_DIR")
    results = results or (res_dir / "full-10k" if res_dir else None)
    if results is None or not (results / "model.joblib").is_file():
        raise typer.BadParameter(f"no model.joblib in {results}")
    terminal = VIDEO_BUILD / "terminal"
    if not any(terminal.glob("*vld-diagnose.txt")):
        raise typer.BadParameter("no captured run: scripts/fresh_clone_check.ps1 first")
    metrics = json.loads((results / "metrics.json").read_text(encoding="utf-8"))
    timeline = json.loads((VIDEO_DIR / "timeline.json").read_text(encoding="utf-8"))
    numbers = case.video_numbers(results / "model.joblib", metrics, terminal, timeline)
    case.write(numbers, VIDEO_BUILD / "video_numbers.json")
    typer.echo(f"case        : {numbers['case_reason']}")
    for key, value in numbers["captions"].items():
        typer.echo(f"  {key:<20}: {value}")


def _timeline_scenes(source: str) -> dict[str, int]:
    import json

    tl = json.loads((VIDEO_DIR / "timeline.json").read_text(encoding="utf-8"))
    return {s["id"]: s["frames"] for sec in tl["sections"] for s in sec["scenes"]
            if s["source"] == source}


@video_app.command("charts")
def video_charts_cmd(
    only: str = typer.Option(None, help="Render only this chart scene id"),
) -> None:
    """Animated chart frame sequences -> $VLD_RESULTS_DIR/video/charts/<scene>/."""
    from vld.video import charts

    res_dir = resolve_dir("VLD_RESULTS_DIR")
    if res_dir is None:
        raise typer.BadParameter("VLD_RESULTS_DIR is not set (see .env)")
    scenes = _timeline_scenes("chart")
    if only:
        scenes = {only: scenes[only]}
    for scene, frames in scenes.items():
        out = res_dir / "video" / "charts" / scene
        n = charts.render_sequence(scene, out, frames)
        typer.echo(f"{scene:<22}: {n} frames -> {out}")


CAUSE_OF_SCENE = {"cause_real_leak": "real_leak", "cause_outgassing": "high_outgassing",
                  "cause_virtual_leak": "virtual_leak", "cause_degraded_pump": "degraded_pump",
                  "cause_restriction": "restriction"}


def gas_scale(scene: str) -> float:
    """log10(end pressure with the scene's fault / normal end pressure), from the same
    noise-free runs as the charts; sets how much of the fault's gas a Blender scene shows."""
    import math

    from vld.video import charts

    label = CAUSE_OF_SCENE.get(scene)
    if label is None:
        return 0.0
    normal = charts._curves(charts.default_params())["pd_p"][-1]
    fault = charts._curves(charts._fault(label))["pd_p"][-1]
    return max(math.log10(fault / normal), 0.0)


@video_app.command("blender")
def video_blender_cmd(
    scene: str = typer.Option(..., help="Blender scene id from video/timeline.json"),
    frames: str = typer.Option(None, help="frame range A-B (default: the whole scene)"),
    device: str = typer.Option(None, help="OPTIX, CUDA, METAL or CPU"),
    samples: int = typer.Option(None, help="override the sample count (default 64)"),
    percent: int = typer.Option(100, help="resolution percentage (quick tests)"),
    resume: bool = typer.Option(False, help="skip frames that already exist"),
    out: Path = typer.Option(None, help="default: $VLD_RESULTS_DIR/video/blender/<scene>"),
    log_benchmark: bool = typer.Option(False, help="append a row to handoff/machines.md"),
) -> None:
    """Render one Blender scene of the explainer video (video/blender/scenes.py)."""
    import datetime

    from vld import render

    scenes = _timeline_scenes("blender")
    if scene not in scenes:
        raise typer.BadParameter(f"unknown scene {scene!r}; use one of {sorted(scenes)}")
    res_dir = resolve_dir("VLD_RESULTS_DIR")
    if out is None and res_dir is None:
        raise typer.BadParameter("pass --out or set VLD_RESULTS_DIR")
    out = out or res_dir / "video" / "blender" / scene
    scale = gas_scale(scene)
    try:
        res = render.run_script(
            VIDEO_DIR / "blender" / "scenes.py", scene, out, frames=frames, device=device,
            samples=samples, percent=percent, resume=resume,
            extra=["--gas-scale", f"{scale:.3f}"],
            on_frame=lambda f: typer.echo(f"frame {f.number:4d}: {f.seconds:7.2f} s  {f.path}"))
    except render.RenderError as err:
        typer.echo(f"error: {err}", err=True)
        raise typer.Exit(1) from err
    n = len(res.frames)
    if n == 0:
        typer.echo("nothing to render: every frame in the range already exists (--resume)")
        return
    typer.echo(f"device     : {res.device}")
    typer.echo(f"frames     : {n} at {res.resolution} ({percent} %), {res.samples} samples")
    typer.echo(f"sec/frame  : {res.sec_per_frame:.2f} s")
    typer.echo(f"total      : {res.wall_seconds:.1f} s wall-clock")
    if log_benchmark:
        md = render.handoff_dir() / "machines.md"
        first, last = res.frames[0].number, res.frames[-1].number
        render.append_benchmark(md, [
            datetime.date.today().isoformat(), "video", scene,
            os.getenv("VLD_MACHINE", platform.node()), res.device.split(" (")[0],
            res.resolution + ("" if percent == 100 else f" @{percent}%"),
            str(res.samples), f"{first}-{last}", f"{res.sec_per_frame:.2f}",
            f"{res.wall_seconds:.0f} s",
            f"first frame {res.frames[0].seconds:.1f} s; gas scale {scale:.2f}"])
        typer.echo(f"benchmark  : row appended to {md}")


@video_app.command("captions")
def video_captions_cmd(
    media: Path = typer.Option(Path("docs/media"), help="Folder with numbers.json"),
) -> None:
    """Resolve video/script.json into video/build/captions.json and explainer.srt."""
    import json

    from vld.video import captions

    timeline = json.loads((VIDEO_DIR / "timeline.json").read_text(encoding="utf-8"))
    script = json.loads((VIDEO_DIR / "script.json").read_text(encoding="utf-8"))
    numbers = captions.load_numbers(media, VIDEO_BUILD)
    resolved = captions.resolve(script, numbers)
    VIDEO_BUILD.mkdir(parents=True, exist_ok=True)
    (VIDEO_BUILD / "captions.json").write_text(
        json.dumps(resolved, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (VIDEO_BUILD / "explainer.srt").write_text(captions.to_srt(resolved, timeline),
                                               encoding="utf-8")
    typer.echo(f"captions    : {len(resolved)} -> {VIDEO_BUILD / 'captions.json'}")
    typer.echo(f"subtitles   : {VIDEO_BUILD / 'explainer.srt'}")


@video_app.command("check")
def video_check_cmd(
    allow_incomplete: bool = typer.Option(False, help="Write the manifest and exit 0 anyway"),
) -> None:
    """Check every frame-sequence scene against timeline.json; write video/build/manifest.json."""
    import json

    from vld.video import assets

    results = resolve_dir("VLD_RESULTS_DIR")
    if results is None:
        raise typer.BadParameter("VLD_RESULTS_DIR is not set (see .env)")
    timeline = json.loads((VIDEO_DIR / "timeline.json").read_text(encoding="utf-8"))
    report = assets.check(assets.frame_scenes(timeline), results / "video")
    assets.write_manifest(report, VIDEO_BUILD / "manifest.json")
    for scene, r in report.items():
        flags = []
        if r["missing"]:
            flags.append(f"{len(r['missing'])} missing")
        if r["empty"]:
            flags.append(f"{len(r['empty'])} empty")
        if r["conflicts"]:
            flags.append(f"{len(r['conflicts'])} sync conflicts")
        typer.echo(f"{scene:22s} {r['found']:4d}/{r['frames']:<4d} {'ok' if r['ok'] else ', '.join(flags)}")
    bad = [s for s, r in report.items() if not r["ok"]]
    typer.echo(f"manifest    : {VIDEO_BUILD / 'manifest.json'}")
    if bad and not allow_incomplete:
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
