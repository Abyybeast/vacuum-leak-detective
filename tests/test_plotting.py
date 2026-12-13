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
