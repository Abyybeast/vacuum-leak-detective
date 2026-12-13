"""MATLAB-style matplotlib helpers (colors, grid, log pressure axis)."""

import matplotlib.pyplot as plt
import numpy as np

from vld.units import pa_to_torr

# MATLAB default line color order (R2014b+ "lines" colormap).
COLORS = ["#0072BD", "#D95319", "#EDB120", "#7E2F8E", "#77AC30", "#4DBEEE", "#A2142F"]
FIGURE_BG = "#F0F0F0"
AXES_BG = "#FFFFFF"
FONT = ["Arial", "Helvetica", "DejaVu Sans"]


def matlab_axes(ax) -> None:
    """Box on, grid on (light dotted), ticks inside, MATLAB colors and fonts."""
    ax.set_facecolor(AXES_BG)
    ax.set_prop_cycle(color=COLORS)
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_color("#262626")
        spine.set_linewidth(0.6)
    ax.grid(True, which="major", linestyle=":", linewidth=0.6, color="#B0B0B0")
    ax.tick_params(direction="in", which="both", top=True, right=True, colors="#262626",
                   labelsize=9)


def new_figure(width: float = 7.0, height: float = 4.2):
    """A MATLAB-looking figure window with one axes."""
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = FONT
    fig, ax = plt.subplots(figsize=(width, height), dpi=150, facecolor=FIGURE_BG)
    matlab_axes(ax)
    return fig, ax


def to_unit(p_pa, unit: str):
    """Convert Pa to the display unit ('Torr' default, or 'Pa')."""
    if unit == "Torr":
        return pa_to_torr(p_pa)
    if unit == "Pa":
        return np.asarray(p_pa, dtype=float)
    raise ValueError("unit must be 'Torr' or 'Pa'")


def plot_pumpdown(result, unit: str = "Torr", title: str = "Pump-down, 50 L chamber",
                  mark_pa: float = 1e-3):
    """Log P vs time [min], with roughing and turbo stages shaded and the crossover marked."""
    fig, ax = new_figure()
    t_min = result.t / 60.0
    ax.semilogy(t_min, to_unit(result.p, unit), linewidth=1.5, color=COLORS[0],
                label="Chamber pressure")

    if result.t_cross is not None:
        tc = result.t_cross / 60.0
        ax.axvspan(0, tc, color=COLORS[1], alpha=0.07, linewidth=0)
        ax.axvspan(tc, t_min[-1], color=COLORS[0], alpha=0.05, linewidth=0)
        ax.axvline(tc, color=COLORS[1], linestyle="--", linewidth=1.0,
                   label=f"Crossover to turbo ({tc:.1f} min)")
        y_text = to_unit(1e4, unit)
        ax.text(tc / 2, y_text, "Roughing pump", ha="center", fontsize=9, color=COLORS[1])
        ax.text((tc + t_min[-1]) / 2, y_text, "Turbo pump", ha="center", fontsize=9,
                color=COLORS[0])

    t_mark = result.time_to(mark_pa)
    if t_mark is not None:
        y_mark = to_unit(mark_pa, unit)
        ax.plot(t_mark / 60.0, y_mark, "o", color=COLORS[4], markersize=5,
                label=f"{y_mark:.1e} {unit} reached at {t_mark / 60:.1f} min")

    ax.set_xlim(0, t_min[-1])
    ax.set_xlabel("Time (min)", fontsize=10)
    ax.set_ylabel(f"Pressure ({unit})", fontsize=10)
    ax.set_title(title, fontsize=11, fontweight="bold")
    ax.legend(loc="upper right", fontsize=8, frameon=True, edgecolor="#262626", fancybox=False)
    fig.tight_layout()
    return fig


def plot_examples(df, manifest: dict, per_class: int = 3, unit: str = "Torr"):
    """Grid: one row per fault class; pump-down (log P vs log t) and normalized RoR curves."""
    classes = manifest["classes"]
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = FONT
    fig, axes = plt.subplots(len(classes), 2, figsize=(9.0, 2.0 * len(classes)), dpi=130,
                             facecolor=FIGURE_BG, squeeze=False)
    pd_t = np.asarray(manifest["pd_t"])
    ror_t = np.asarray(manifest["ror_t"])
    for row, label in enumerate(classes):
        ax_pd, ax_ror = axes[row]
        matlab_axes(ax_pd)
        matlab_axes(ax_ror)
        examples = df[df["label"] == label].head(per_class)
        for k, (_, sc) in enumerate(examples.iterrows()):
            color = COLORS[k % len(COLORS)]
            ax_pd.loglog(pd_t[1:] / 60.0, to_unit(sc["pd_p"][1:], unit), color=color,
                         linewidth=1.0)
            p = np.asarray(sc["ror_p"], dtype=float)
            rise = (p - p[0]) / (p[-1] - p[0]) if p[-1] != p[0] else p * 0
            ax_ror.plot(ror_t, rise, color=color, linewidth=1.0,
                        label=f"#{int(sc['scenario'])}")
        ax_ror.plot(ror_t, ror_t / ror_t[-1], color="#808080", linestyle=":", linewidth=0.8)
        ax_pd.set_ylabel(f"{label}\n({unit})", fontsize=9, fontweight="bold")
        ax_ror.set_ylabel("Normalized rise", fontsize=8)
        ax_ror.set_xlim(0, ror_t[-1])
        if row == 0:
            ax_pd.set_title("Pump-down", fontsize=10, fontweight="bold")
            ax_ror.set_title("Rate of rise after 30 min (dotted: linear)", fontsize=10,
                             fontweight="bold")
        if row == len(classes) - 1:
            ax_pd.set_xlabel("Time (min)", fontsize=9)
            ax_ror.set_xlabel("Time after valve closed (s)", fontsize=9)
    fig.tight_layout()
    return fig
