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


if __name__ == "__main__":
    app()
