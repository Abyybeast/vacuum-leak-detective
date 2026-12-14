"""Animated pressure charts for the explainer video, as PNG frame sequences.

Every curve is simulated here with the project's own code (noise-free `run_scenario` on the
default chamber of `case.default_params`), drawn in the MATLAB look of `vld.plotting`. A
curve is revealed over the first REVEAL of the scene and then held, so the last frame equals
the static figure.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from vld import plotting  # noqa: E402
from vld.generate import ROR_DT, run_scenario  # noqa: E402
from vld.video.case import CASE_LEAK, default_params  # noqa: E402

REVEAL = 0.7  # fraction of the scene over which the curves are drawn
NORMAL, FAULT, AFTER = plotting.COLORS[0], plotting.COLORS[1], plotting.COLORS[4]
OUTGAS, TRAPPED = plotting.COLORS[2], plotting.COLORS[3]


def _fault(label: str, q_leak: float = CASE_LEAK) -> dict:
    """Default chamber with one mid-range fault of `faults.sample_params` (plan, Task 4)."""
    p = default_params()
    p["label"] = label
    if label == "real_leak":
        p["q_leak"] = q_leak
    elif label == "high_outgassing":
        p["q1"] *= 10.0
        p["alpha"] = 0.75
    elif label == "virtual_leak":
        p["v_trap"] = 5e-6  # 5 mL trapped volume
        p["c_virtual"] = p["v_trap"] / 250.0  # tau = 250 s (dataset range 200-700 s)
    elif label == "degraded_pump":
        p["speed_factor"], p["fault_stage"] = 0.4, 1  # turbo at 40 % of spec
    elif label == "restriction":
        p["conductance_factor"], p["fault_stage"] = 0.15, 1  # turbo line at 15 %
    else:
        raise ValueError(label)
    return p


TITLES = {
    "real_leak": "Real leak", "high_outgassing": "High outgassing",
    "virtual_leak": "Virtual leak", "degraded_pump": "Degraded turbo pump",
    "restriction": "Restricted pump line",
}
CAUSE_SCENES = {"chart_real_leak": "real_leak", "chart_outgassing": "high_outgassing",
                "chart_virtual_leak": "virtual_leak", "chart_degraded_pump": "degraded_pump",
                "chart_restriction": "restriction"}
CHART_SCENES = (*CAUSE_SCENES, "chart_ror_shapes", "chart_case_ror", "chart_case_after")


def _curves(params: dict) -> dict:
    c = run_scenario(params, None)
    ror_t = np.arange(len(c["ror_p"])) * ROR_DT
    return {"pd_t": c["pd_t"][1:] / 60.0, "pd_p": plotting.to_unit(c["pd_p"][1:], "Torr"),
            "ror_t": ror_t, "ror_p": plotting.to_unit(c["ror_p"], "Torr")}


def _figure(size: tuple[int, int], ncols: int):
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = plotting.FONT
    dpi = 100
    scale = size[0] / 1920  # fonts and lines are designed for 1920 px wide
    fig, axes = plt.subplots(1, ncols, figsize=(size[0] / dpi, size[1] / dpi), dpi=dpi,
                             facecolor=plotting.FIGURE_BG, squeeze=False)
    for ax in axes[0]:
        plotting.matlab_axes(ax)
        ax.tick_params(labelsize=17 * scale)
    return fig, list(axes[0]), scale


def _style(ax, scale: float, title: str, xlabel: str, ylabel: str) -> None:
    ax.set_title(title, fontsize=22 * scale, fontweight="bold")
    ax.set_xlabel(xlabel, fontsize=18 * scale)
    ax.set_ylabel(ylabel, fontsize=18 * scale)


def _legend(ax, scale: float, loc: str) -> None:
    ax.legend(loc=loc, fontsize=16 * scale, frameon=True, edgecolor="#262626", fancybox=False)


class _Line:
    """A curve drawn up to a fraction of its points."""

    def __init__(self, ax, x, y, revealed_from: float, revealed_to: float, **kw):
        self.x, self.y = np.asarray(x), np.asarray(y)
        self.a, self.b = revealed_from, revealed_to
        (self.line,) = ax.plot([], [], **kw)

    def update(self, frac: float) -> None:
        f = np.clip((frac - self.a) / max(self.b - self.a, 1e-9), 0.0, 1.0)
        # Reveal by x value, not by sample index (pump-down samples are log-spaced in time).
        cut = self.x[0] + f * (self.x[-1] - self.x[0])
        keep = self.x <= cut if f > 0 else np.zeros(len(self.x), dtype=bool)
        self.line.set_data(self.x[keep], self.y[keep])


def _build(scene: str, size: tuple[int, int]):
    """Figure plus the animated lines of one scene."""
    lines: list[_Line] = []
    normal = _curves(default_params())
    if scene in CAUSE_SCENES:
        label = CAUSE_SCENES[scene]
        fault = _curves(_fault(label))
        fig, (ax_pd, ax_ror), s = _figure(size, 2)
        lw = 3.0 * s
        for curves, name, color, a in ((normal, "Normal chamber", NORMAL, 0.0),
                                       (fault, TITLES[label], FAULT, 0.0)):
            lines.append(_Line(ax_pd, curves["pd_t"], curves["pd_p"], a, REVEAL * 0.6,
                               color=color, linewidth=lw, label=name))
            lines.append(_Line(ax_ror, curves["ror_t"], curves["ror_p"], REVEAL * 0.6, REVEAL,
                               color=color, linewidth=lw, label=name))
        ax_pd.set_yscale("log")
        ax_pd.set_xlim(0, normal["pd_t"][-1])
        lo = min(normal["pd_p"].min(), fault["pd_p"].min())
        ax_pd.set_ylim(lo / 3, 2e3)
        ax_ror.set_xlim(0, normal["ror_t"][-1])
        ax_ror.set_ylim(0, 1.08 * max(normal["ror_p"].max(), fault["ror_p"].max()))
        _style(ax_pd, s, "Pump-down", "Time since pump start (min)", "Pressure (Torr)")
        _style(ax_ror, s, "Rate-of-rise test (valve closed)", "Time after valve closed (s)",
               "Pressure (Torr)")
        _legend(ax_pd, s, "upper right")
        _legend(ax_ror, s, "upper left")
    elif scene == "chart_ror_shapes":
        # The pressure curves of the three causes look alike over 300 s (that is why leaks
        # and outgassing get confused), so the chart shows the rise RATE dP/dt, relative to
        # its value in the first 10 s: constant for a leak, slowly falling for outgassing,
        # falling fastest for a virtual leak (it reaches zero once the trapped pocket is empty).
        fig, (ax,), s = _figure(size, 1)
        shapes = (("real_leak", "Real leak: constant rate (straight line)", FAULT),
                  ("high_outgassing", "Outgassing: slowly falling rate", OUTGAS),
                  ("virtual_leak", "Virtual leak: fastest-falling rate (levels off later)", TRAPPED))
        for k, (label, name, color) in enumerate(shapes):
            c = _curves(_fault(label))
            rate = np.gradient(c["ror_p"], c["ror_t"])
            rel = rate / rate[:10].mean()
            a = k * REVEAL / 3
            lines.append(_Line(ax, c["ror_t"], rel, a, a + REVEAL / 3,
                               color=color, linewidth=3.5 * s, label=name))
        ax.set_xlim(0, 300)
        ax.set_ylim(0, 1.15)
        _style(ax, s, "Rate-of-rise: how fast the pressure climbs tells the cause",
               "Time after valve closed (s)", "Rise rate (relative to the first 10 s)")
        _legend(ax, s, "lower left")
    elif scene in ("chart_case_ror", "chart_case_after"):
        fig, (ax,), s = _figure(size, 1)
        leak = _curves(_fault("real_leak"))
        if scene == "chart_case_ror":
            lines.append(_Line(ax, normal["ror_t"], normal["ror_p"], 0.0, REVEAL,
                               color=NORMAL, linewidth=3.5 * s, label="Healthy chamber"))
            lines.append(_Line(ax, leak["ror_t"], leak["ror_p"], 0.0, REVEAL,
                               color=FAULT, linewidth=3.5 * s, label="Case-study chamber"))
            title = "Case study: rate-of-rise test"
        else:
            ax.plot(leak["ror_t"], leak["ror_p"], color=FAULT, linewidth=3.0 * s, alpha=0.35,
                    label="Before the fix")
            lines.append(_Line(ax, normal["ror_t"], normal["ror_p"], 0.0, REVEAL,
                               color=AFTER, linewidth=3.5 * s, label="After the fix"))
            title = "After replacing the O-ring"
        ax.set_xlim(0, 300)
        ax.set_ylim(0, 1.08 * leak["ror_p"].max())
        _style(ax, s, title, "Time after valve closed (s)", "Pressure (Torr)")
        _legend(ax, s, "upper left")
    else:
        raise ValueError(f"unknown chart scene {scene!r}")
    fig.tight_layout()
    return fig, lines


def render_sequence(scene_id: str, out: Path, frames: int,
                    size: tuple[int, int] = (1920, 880)) -> int:
    """Write frame_0001.png .. frame_NNNN.png of one chart scene; returns the frame count."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    fig, lines = _build(scene_id, size)
    try:
        for i in range(frames):
            frac = i / max(frames - 1, 1)
            for line in lines:
                line.update(frac)
            fig.savefig(out / f"frame_{i + 1:04d}.png", facecolor=fig.get_facecolor())
    finally:
        plt.close(fig)
    return frames
