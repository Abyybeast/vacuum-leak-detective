import importlib

import pytest
from typer.testing import CliRunner

import vld
from vld.cli import app

MODULES = [
    "units", "physics", "simulate", "faults", "generate",
    "features", "diagnose", "plotting", "resources", "cli",
]


def test_auto_workers_is_bounded(monkeypatch) -> None:
    from vld import resources

    monkeypatch.setattr(resources.os, "cpu_count", lambda: 12)
    monkeypatch.setattr(resources, "total_ram_bytes", lambda: 8 * 1024**3)
    # 8 GB - 4 GB reserve = 4 GB -> 10 workers at 400 MB; 11 by CPU -> 10.
    assert resources.auto_workers() == 10
    monkeypatch.setattr(resources, "total_ram_bytes", lambda: 4 * 1024**3)
    assert resources.auto_workers() == 1
    assert resources.resolve_workers("3") == 3
    with pytest.raises(ValueError):
        resources.resolve_workers(0)


def test_version() -> None:
    assert vld.__version__ == "0.1.0"


@pytest.mark.parametrize("name", MODULES)
def test_modules_import(name: str) -> None:
    module = importlib.import_module(f"vld.{name}")
    assert module.__doc__, f"vld.{name} needs a module docstring"


def test_info_reports_machine_and_paths(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("VLD_MACHINE", "testbox")
    monkeypatch.setenv("VLD_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("VLD_RESULTS_DIR", raising=False)
    monkeypatch.chdir(tmp_path)  # no .env here, so only the variables above apply

    result = CliRunner().invoke(app, ["info"])

    assert result.exit_code == 0, result.output
    assert "machine     : testbox" in result.output
    assert f"{tmp_path.resolve()} [exists]" in result.output
    assert "unset (VLD_RESULTS_DIR)" in result.output
