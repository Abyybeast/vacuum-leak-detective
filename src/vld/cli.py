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
    res = simulate.pumpdown(simulate.default_system(), t_end=minutes * 60)
    plotting.plot_pumpdown(res, unit=unit).savefig(out)
    typer.echo(f"crossover   : {res.t_cross / 60:.1f} min")
    t3 = res.time_to(1e-3)
    typer.echo(f"1e-3 Pa at  : {t3 / 60:.1f} min" if t3 else "1e-3 Pa     : not reached")
    typer.echo(f"saved       : {out}")


if __name__ == "__main__":
    app()
