"""Case study of the explainer video: the default chamber with a real leak.

`default_params` turns the default chamber of `simulate.default_system()` into the flat
parameter dict of the dataset (`faults.sample_params`), so the case runs through exactly the
same code as the 10,000 dataset chambers: `generate.run_scenario` with gauge noise,
`features.extract`, the rule baseline and the saved ML model.
"""

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from vld import diagnose, faults, features, generate
from vld.chamber import ChamberGeometry
from vld.portfolio import _sci

CASE_LEAK = 2e-5  # Pa m^3/s, the README headline leak (inside the real_leak class range)
FALLBACK_LEAKS = (1e-5, 3e-5, 5e-6, 4e-5)  # tried in order if the model misses CASE_LEAK


def default_params(q_leak: float = 0.0) -> dict:
    """The default ~50 L chamber as a dataset parameter dict (values of
    simulate.default_system; gauge without calibration error)."""
    g = ChamberGeometry()
    rough_d, rough_l = g.rough_line()
    turbo_d, turbo_l = g.pump_line()
    return {
        "label": "real_leak" if q_leak > 0 else "normal",
        "volume": g.inner_volume(), "area": g.wall_area(),
        "q1": 3e-6, "alpha": 1.0, "q_leak": q_leak, "v_trap": 0.0, "c_virtual": 0.0,
        "rough_speed": 8.0 / 3600, "rough_p_ult": 1.0, "rough_d": rough_d, "rough_L": rough_l,
        "turbo_speed": 0.25, "turbo_p_ult": 1e-7, "turbo_d": turbo_d, "turbo_L": turbo_l,
        "p_cross": 13.0, "speed_factor": 1.0, "conductance_factor": 1.0, "fault_stage": -1,
        "gauge_scale_pirani": 1.0, "gauge_scale_ion": 1.0, "gauge_noise": 0.02,
        "t_iso": faults.T_ISO,
    }


def _manifest(pd_t) -> dict:
    ror_t = np.arange(0.0, generate.ROR_DURATION + generate.ROR_DT / 2, generate.ROR_DT)
    return {"pd_t": list(map(float, pd_t)), "ror_t": list(map(float, ror_t))}


def diagnose_case(params: dict, model_path: Path, seed: int = 7) -> dict:
    """One noisy measurement of the chamber, classified by the saved ML model and by the rule
    baseline with the limits stored next to it."""
    curves = generate.run_scenario(params, np.random.default_rng(seed))
    df = pd.DataFrame([{**params, "pd_p": curves["pd_p"], "ror_p": curves["ror_p"]}])
    x = features.extract(df, _manifest(curves["pd_t"]))
    saved = diagnose.load_model(model_path)
    proba = saved["model"].predict_proba(x[saved["features"]])[0]
    best = int(np.argmax(proba))
    rules = diagnose.RuleBaseline()
    rules.limits = saved["rules_limits"]
    return {"ml_label": str(saved["model"].classes_[best]), "ml_p": float(proba[best]),
            "rules_label": str(rules.predict(x)[0])}


def choose_leak(model_path: Path, start: float = CASE_LEAK) -> tuple[float, dict, str]:
    """The case-study leak rate: `start` if the ML model calls it real_leak, else the first
    fallback rate that it does (the reason is written next to the numbers)."""
    for q in (start, *FALLBACK_LEAKS):
        out = diagnose_case(default_params(q), model_path)
        if out["ml_label"] == "real_leak":
            reason = ("headline leak rate, classified real_leak by the ML model" if q == start
                      else f"{start:g} was classified {out['ml_label']}; first fallback "
                           f"rate classified real_leak")
            return q, out, reason
    raise RuntimeError("the ML model does not classify any case leak rate as real_leak")


def small_run_numbers(diagnose_output: str) -> dict:
    """Accuracies printed by `vld diagnose` (the small run captured for the video)."""
    rules = re.search(r"Rule baseline\s*:\s*accuracy ([\d.]+ %)", diagnose_output)
    ml = re.search(r"Gradient boosting\s*:\s*accuracy ([\d.]+ %)", diagnose_output)
    if not (rules and ml):
        raise ValueError("no vld diagnose accuracies in the captured output")
    return {"rules_accuracy": rules.group(1), "ml_accuracy": ml.group(1)}


def read_log(path: Path) -> str:
    """A captured terminal log; PowerShell 5.1's Tee-Object writes UTF-16 with a BOM."""
    raw = Path(path).read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig", errors="replace")


def _ror_slope(params: dict) -> float:
    p = generate.run_scenario(params, None)["ror_p"]
    return float((p[-1] - p[0]) / generate.ROR_DURATION)


def video_numbers(model_path: Path, metrics: dict, terminal: Path, timeline: dict) -> dict:
    """Everything the video quotes beyond numbers.json, with display strings in 'captions'."""
    q, diag, reason = choose_leak(model_path)
    normal, leak = default_params(), default_params(q)
    ratio = _ror_slope(leak) / _ror_slope(normal)
    gen_log = read_log(next(terminal.glob("*vld-generate.txt")))
    n_small = int(re.search(r"scenarios\s*:\s*(\d+)", gen_log).group(1))
    small = small_run_numbers(read_log(next(terminal.glob("*vld-diagnose.txt"))))
    captions = {
        "t_iso": f"{faults.T_ISO / 60:.0f} min",
        "ror_duration": f"{generate.ROR_DURATION:.0f} s",
        "small_run_n": f"{n_small:,}",
        "small_rules_accuracy": small["rules_accuracy"],
        "small_ml_accuracy": small["ml_accuracy"],
        "case_leak_rate": f"{_sci(q, 0)} Pa·m³/s",
        "case_ror_ratio": f"{ratio:.1f}x",
        "case_ml_label": diag["ml_label"].replace("_", " "),  # on screen: "real leak"
        "case_ml_p": f"{diag['ml_p']:.2f}",
        "case_rules_label": diag["rules_label"].replace("_", " "),
        "ml_real_leak_recall": f"{100 * metrics['ml']['recall']['real_leak']:.1f} %",
        "github_url": timeline["github_url"],
    }
    return {
        "captions": captions,
        "values": {"case_q_leak": q, "case_volume_m3": normal["volume"], "ror_ratio": ratio,
                   **diag, "small_run_n": n_small},
        "case_reason": reason,
        "sources": {"case": "vld.video.case (ML model results/full-10k/model.joblib)",
                    "small_run": str(terminal), "recall": "results/full-10k/metrics.json",
                    "github_url": "video/timeline.json"},
    }


def write(numbers: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(numbers, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
