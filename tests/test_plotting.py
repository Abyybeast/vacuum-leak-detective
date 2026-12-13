import matplotlib

matplotlib.use("Agg")

from vld import plotting, simulate


def test_matlab_colors_in_order() -> None:
    assert plotting.COLORS[:3] == ["#0072BD", "#D95319", "#EDB120"]


def test_pumpdown_figure_has_matlab_look(tmp_path) -> None:
    res = simulate.pumpdown(simulate.default_system(), t_end=1200.0)
    fig = plotting.plot_pumpdown(res, unit="Torr")
    ax = fig.axes[0]
    assert ax.get_yscale() == "log"
    assert "Torr" in ax.get_ylabel()
    assert matplotlib.colors.to_hex(fig.get_facecolor()).upper() == "#F0F0F0"
    assert matplotlib.colors.to_hex(ax.get_facecolor()).upper() == "#FFFFFF"
    out = tmp_path / "pd.png"
    fig.savefig(out)
    assert out.stat().st_size > 10_000


def test_pumpdown_figure_pa_toggle() -> None:
    res = simulate.pumpdown(simulate.default_system(), t_end=600.0)
    fig = plotting.plot_pumpdown(res, unit="Pa")
    assert "Pa" in fig.axes[0].get_ylabel()


def test_example_grid_has_two_panels_per_class(tmp_path) -> None:
    from vld import faults, generate

    generate.generate(n=12, seed=5, out=tmp_path / "run", workers=1, progress=False)
    df, man = generate.load(tmp_path / "run")
    fig = plotting.plot_examples(df, man, per_class=2)
    assert len(fig.axes) == 2 * len(faults.FAULTS)
    assert fig.axes[0].get_yscale() == "log"


def test_cli_generate_and_plot_examples(tmp_path, monkeypatch) -> None:
    from typer.testing import CliRunner

    from vld.cli import app

    monkeypatch.setenv("VLD_RESULTS_DIR", str(tmp_path / "results"))
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()
    gen = runner.invoke(app, ["generate", "--n", "6", "--workers", "1", "--seed", "2",
                              "--out", str(tmp_path / "run")])
    assert gen.exit_code == 0, gen.output
    assert "duration" in gen.output
    fig = runner.invoke(app, ["plot-examples", "--data", str(tmp_path / "run"),
                              "--per-class", "1"])
    assert fig.exit_code == 0, fig.output
    assert (tmp_path / "results" / "figures" / "examples_run.png").exists()
