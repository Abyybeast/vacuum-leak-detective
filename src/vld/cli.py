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


if __name__ == "__main__":
    app()
