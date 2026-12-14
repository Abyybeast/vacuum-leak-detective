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


def plot_headline(case: dict, unit: str = "Torr"):
    """Normal vs leaking chamber: pump-down (log P vs min) and rate-of-rise (P vs s).

    `case` comes from portfolio.headline_case. In the RoR test a real leak adds a constant
    slope Q_leak / V on top of the outgassing rise (gas balance with S_eff = 0).
    """
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = FONT
    fig, (ax_pd, ax_ror) = plt.subplots(1, 2, figsize=(11.0, 4.2), dpi=150,
                                        facecolor=FIGURE_BG)
    matlab_axes(ax_pd)
    matlab_axes(ax_ror)
    leak_label = f"Real leak {case['q_leak']:.0e} Pa·m³/s".replace("e-0", "e-")
    for key, label, color in (("normal", "Normal chamber", COLORS[0]),
                              ("leak", leak_label, COLORS[1])):
        pd, ror = case[key]["pumpdown"], case[key]["ror"]
        ax_pd.semilogy(pd.t[1:] / 60.0, to_unit(pd.p[1:], unit), color=color, linewidth=1.5,
                       label=label)
        slope = to_unit(case[key]["ror_slope"], unit)
        ax_ror.plot(ror.t, to_unit(ror.p, unit), color=color, linewidth=1.5,
                    label=f"{label}: {slope:.1e} {unit}/s")
    ax_pd.set_xlim(0, case["t_iso"] / 60.0)
    ax_pd.set_xlabel("Time since pump start (min)", fontsize=10)
    ax_pd.set_ylabel(f"Pressure ({unit})", fontsize=10)
    ax_pd.set_title("1. Pump-down: the leak raises the base pressure", fontsize=11,
                    fontweight="bold")
    ax_ror.set_xlim(0, case["leak"]["ror"].t[-1])
    ax_ror.set_ylim(bottom=0)
    ax_ror.set_xlabel("Time after the gate valve closed (s)", fontsize=10)
    ax_ror.set_ylabel(f"Pressure ({unit})", fontsize=10)
    ax_ror.set_title("2. Rate-of-rise test: a leak rises in a straight line", fontsize=11,
                     fontweight="bold")
    for ax in (ax_pd, ax_ror):
        ax.legend(loc="upper right" if ax is ax_pd else "upper left", fontsize=8, frameon=True,
                  edgecolor="#262626", fancybox=False)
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


def _short(label: str) -> str:
    return label.replace("_", "\n")


def plot_confusions(cm_rules, cm_ml, classes, metrics: dict):
    """Two confusion matrices side by side (rows = true class, counts in cells)."""
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = FONT
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 5.0), dpi=130, facecolor=FIGURE_BG)
    for ax, cm, name, key in ((axes[0], cm_rules, "Rule baseline", "rules"),
                              (axes[1], cm_ml, "Gradient boosting", "ml")):
        cm = np.asarray(cm)
        ax.imshow(cm, cmap="Blues", vmin=0, vmax=cm.sum(axis=1).max())
        for i in range(cm.shape[0]):
            for j in range(cm.shape[1]):
                color = "white" if cm[i, j] > 0.55 * cm.sum(axis=1).max() else "#262626"
                ax.text(j, i, str(cm[i, j]), ha="center", va="center", fontsize=9, color=color)
        ax.set_xticks(range(len(classes)), [_short(c) for c in classes], fontsize=8)
        ax.set_yticks(range(len(classes)), [_short(c) for c in classes], fontsize=8)
        ax.set_xlabel("Predicted class", fontsize=9)
        ax.set_ylabel("True class", fontsize=9)
        s = metrics[key]
        ax.set_title(f"{name}: accuracy {100 * s['accuracy']:.1f} %, macro-F1 {s['macro_f1']:.3f}",
                     fontsize=10, fontweight="bold")
        for spine in ax.spines.values():
            spine.set_color("#262626")
    fig.tight_layout()
    return fig


def plot_importance(importance):
    """Horizontal bars of permutation importance (mean drop in macro-F1, with std)."""
    fig, ax = new_figure(7.0, 4.5)
    names = [r[0] for r in importance][::-1]
    means = [r[1] for r in importance][::-1]
    stds = [r[2] for r in importance][::-1]
    ax.barh(names, means, xerr=stds, color=COLORS[0], ecolor="#262626", capsize=2)
    ax.set_xlabel("Drop in macro-F1 when the feature is shuffled", fontsize=9)
    ax.set_title("Feature importance (validation set)", fontsize=11, fontweight="bold")
    ax.tick_params(axis="y", labelsize=8)
    fig.tight_layout()
    return fig


def plot_confusing(rows, manifest: dict, cases: list[dict], unit: str = "Torr"):
    """Pump-down and normalized RoR curves of the most confusing test cases (2 per row)."""
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = FONT
    n_rows = max(1, (len(cases) + 1) // 2)
    fig, axes = plt.subplots(n_rows, 4, figsize=(13.0, 2.1 * n_rows), dpi=110,
                             facecolor=FIGURE_BG, squeeze=False)
    pd_t = np.asarray(manifest["pd_t"])
    ror_t = np.asarray(manifest["ror_t"])
    for k in range(n_rows * 2):
        ax_pd, ax_ror = axes[k // 2, 2 * (k % 2)], axes[k // 2, 2 * (k % 2) + 1]
        if k >= len(cases):
            ax_pd.axis("off")
            ax_ror.axis("off")
            continue
        matlab_axes(ax_pd)
        matlab_axes(ax_ror)
        sc, c = rows.iloc[k], cases[k]
        ax_pd.loglog(pd_t[1:] / 60.0, to_unit(sc["pd_p"][1:], unit), color=COLORS[0],
                     linewidth=1.0)
        p = np.asarray(sc["ror_p"], dtype=float)
        rise = (p - p[0]) / (p[-1] - p[0]) if p[-1] != p[0] else p * 0
        ax_ror.plot(ror_t, rise, color=COLORS[1], linewidth=1.0)
        ax_ror.plot(ror_t, ror_t / ror_t[-1], color="#808080", linestyle=":", linewidth=0.8)
        ax_pd.set_title(f"#{c['scenario']} true {c['true']}", fontsize=8, fontweight="bold")
        ax_ror.set_title(f"ML {c['ml']} (p={c['p_true']:.2f}), rules {c['rules']}", fontsize=8)
        ax_pd.tick_params(labelsize=7)
        ax_ror.tick_params(labelsize=7)
    fig.suptitle(f"Most confusing test cases: pump-down ({unit} vs min) and normalized RoR "
                 "(vs s)", fontsize=10, fontweight="bold")
    fig.tight_layout()
    return fig
