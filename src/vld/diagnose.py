"""Rule-based baseline and ML classifier for fault diagnosis.

`run()` does the whole Phase 3 evaluation: features, stratified train/validation/test split,
rule baseline, gradient-boosting classifier (hyperparameters chosen on validation only), test
metrics, figures, report and the saved model.
"""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, recall_score
from sklearn.model_selection import train_test_split

from vld import features, generate
from vld.faults import FAULTS


def split(labels, seed: int = 0, val: float = 0.2, test: float = 0.2):
    """Stratified train/validation/test index arrays (default 60/20/20)."""
    idx = np.arange(len(labels))
    rest, te = train_test_split(idx, test_size=test, stratify=labels, random_state=seed)
    tr, va = train_test_split(
        rest, test_size=val / (1 - test), stratify=labels[rest], random_state=seed
    )
    return tr, va, te


class RuleBaseline:
    """Troubleshooting rules an equipment engineer would apply.

    Limits come from the normal chambers in the training set (the engineer's golden-chamber
    reference: 95th percentile, or 5th for the speed ratio). Then:
    1. Gas load per area above normal -> a gas source problem:
       RoR bending over -> virtual leak; flat base pressure and linear RoR -> real leak;
       otherwise -> high outgassing.
    2. Roughing slower than the spec predicts (time in units of V/S) -> roughing side:
       slow already at high pressure -> degraded pump; only slow near crossover -> restriction
       (a line restriction only bites once the flow leaves the viscous regime).
    3. Effective turbo speed (RoR gas load / base pressure) below the spec -> turbo side. A
       weaker turbo and a restricted turbo line both just lower S_eff; the engineer checks the
       pump first.
    4. Otherwise -> normal.
    """

    RATIO_VIRTUAL = 0.80  # RoR slope ratio / levelling below this = bending over
    RATIO_LINEAR = 0.90  # RoR slope ratio above this = linear
    SLOPE_FLAT = -0.5  # late pump-down log-log slope above this = flat base pressure

    def fit(self, x: pd.DataFrame, y) -> "RuleBaseline":
        normal = x[np.asarray(y) == "normal"]
        self.limits = {
            c: float(np.nanpercentile(normal[c], 95))
            for c in ("log_gas_load_per_area", "t_13Pa_norm", "t_1kPa_norm")
        }
        self.limits["log_speed_ratio"] = float(np.nanpercentile(normal["log_speed_ratio"], 5))
        return self

    def predict_one(self, f) -> str:
        lim = self.limits
        if f["log_gas_load_per_area"] > lim["log_gas_load_per_area"]:
            if f["ror_slope_ratio"] < self.RATIO_VIRTUAL or f["ror_levelling"] < self.RATIO_VIRTUAL:
                return "virtual_leak"
            if f["pd_late_slope"] > self.SLOPE_FLAT and f["ror_slope_ratio"] > self.RATIO_LINEAR:
                return "real_leak"
            return "high_outgassing"
        if not f["t_13Pa_norm"] <= lim["t_13Pa_norm"]:  # also true if crossover never reached
            slow_early = not f["t_1kPa_norm"] <= lim["t_1kPa_norm"]
            return "degraded_pump" if slow_early else "restriction"
        if f["log_speed_ratio"] < lim["log_speed_ratio"]:
            return "degraded_pump"
        return "normal"

    def predict(self, x: pd.DataFrame) -> np.ndarray:
        return np.array([self.predict_one(row) for _, row in x.iterrows()])


def train_ml(x_tr, y_tr, x_va, y_va, seed: int = 0):
    """Gradient boosting; a small grid chosen by validation macro-F1 (the test set is unused)."""
    best, best_f1, best_cfg = None, -1.0, None
    for lr in (0.05, 0.1):
        for depth in (3, None):
            model = HistGradientBoostingClassifier(
                learning_rate=lr, max_depth=depth, max_iter=300, random_state=seed
            ).fit(x_tr, y_tr)
            f1 = f1_score(y_va, model.predict(x_va), average="macro")
            if f1 > best_f1:
                best, best_f1, best_cfg = model, f1, {"learning_rate": lr, "max_depth": depth}
    return best, {"validation_macro_f1": round(best_f1, 4), **best_cfg}


def _scores(y_true, y_pred) -> dict:
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro")), 4),
        "recall": {
            c: round(float(r), 4)
            for c, r in zip(
                FAULTS, recall_score(y_true, y_pred, labels=FAULTS, average=None), strict=True
            )
        },
    }


def _top_confusions(cm: np.ndarray, k: int = 4) -> list[tuple[str, str, int]]:
    pairs = [(FAULTS[i], FAULTS[j], int(cm[i, j]))
             for i in range(len(FAULTS)) for j in range(len(FAULTS)) if i != j and cm[i, j]]
    return sorted(pairs, key=lambda p: -p[2])[:k]


def load_model(path) -> dict:
    return joblib.load(path)


def run(data_dir, out_dir, seed: int = 0) -> dict:
    """Full Phase 3 evaluation; writes metrics.json, report.md, figures and model.joblib."""
    import matplotlib

    matplotlib.use("Agg")
    from vld import plotting

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    df, manifest = generate.load(data_dir)
    x = features.extract(df, manifest)
    y = df["label"].to_numpy()
    tr, va, te = split(y, seed=seed)

    rules = RuleBaseline().fit(x.iloc[tr], y[tr])
    pred_rules = rules.predict(x.iloc[te])
    model, ml_cfg = train_ml(x.iloc[tr], y[tr], x.iloc[va], y[va], seed=seed)
    proba = model.predict_proba(x.iloc[te])
    pred_ml = model.classes_[np.argmax(proba, axis=1)]

    cm_rules = confusion_matrix(y[te], pred_rules, labels=FAULTS)
    cm_ml = confusion_matrix(y[te], pred_ml, labels=FAULTS)
    imp = permutation_importance(model, x.iloc[va], y[va], scoring="f1_macro",
                                 n_repeats=10, random_state=seed)
    importance = sorted(
        ((f, float(m), float(s))
         for f, m, s in zip(features.FEATURES, imp.importances_mean, imp.importances_std,
                            strict=True)),
        key=lambda r: -r[1],
    )

    # Most confusing test cases: ML wrong, lowest probability for the true class first.
    class_pos = {c: i for i, c in enumerate(model.classes_)}
    p_true = proba[np.arange(len(te)), [class_pos[c] for c in y[te]]]
    order = np.lexsort((p_true, pred_ml == y[te]))[:10]
    confusing = [
        {"scenario": int(df["scenario"].iloc[te[i]]), "true": str(y[te[i]]),
         "ml": str(pred_ml[i]), "rules": str(pred_rules[i]), "p_true": round(float(p_true[i]), 3)}
        for i in order
    ]

    metrics = {
        "data": {"dir": str(data_dir), "n": len(df), "seed": manifest["seed"],
                 "data_commit": manifest["git_commit"], "machine": manifest["machine"]},
        "split": {"train": len(tr), "validation": len(va), "test": len(te),
                  "seed": seed},
        "rules": {**_scores(y[te], pred_rules), "limits": rules.limits},
        "ml": {**_scores(y[te], pred_ml), **ml_cfg},
        "confusion_rules": cm_rules.tolist(),
        "confusion_ml": cm_ml.tolist(),
        "top_confusions_rules": _top_confusions(cm_rules),
        "top_confusions_ml": _top_confusions(cm_ml),
        "importance": importance,
        "confusing_cases": confusing,
        "git_commit": generate._git_commit(),
    }
    # Round-trip through JSON so the returned dict equals the file (tuples -> lists).
    metrics = json.loads(json.dumps(metrics))
    (out / "metrics.json").write_text(json.dumps(metrics, indent=1), encoding="utf-8")

    plotting.plot_confusions(cm_rules, cm_ml, FAULTS, metrics).savefig(out / "confusion.png")
    plotting.plot_importance(importance).savefig(out / "importance.png")
    rows = df.iloc[[te[i] for i in order]]
    plotting.plot_confusing(rows, manifest, confusing).savefig(out / "confusing_cases.png")
    joblib.dump(
        {"model": model, "features": features.FEATURES, "classes": list(model.classes_),
         "rules_limits": rules.limits, "git_commit": metrics["git_commit"],
         "data": metrics["data"]},
        out / "model.joblib",
    )
    (out / "report.md").write_text(_report(metrics), encoding="utf-8")
    return metrics


def _pct(v: float) -> str:
    return f"{100 * v:.1f} %"


def _report(m: dict) -> str:
    r, ml = m["rules"], m["ml"]
    d_acc = ml["accuracy"] - r["accuracy"]
    lines = [
        "# Diagnosis report",
        "",
        (
            f"Data: {m['data']['n']} scenarios, seed {m['data']['seed']}, generated on "
            f"{m['data']['machine']} (commit {m['data']['data_commit'][:7]}). "
            f"Split {m['split']['train']}/{m['split']['validation']}/{m['split']['test']} "
            "(train/validation/test, stratified). All numbers below are on the test set."
        ),
        "",
        "| Method | Accuracy | Macro-F1 |",
        "|---|---|---|",
        f"| Rule baseline | {_pct(r['accuracy'])} | {r['macro_f1']:.3f} |",
        f"| Gradient boosting | {_pct(ml['accuracy'])} | {ml['macro_f1']:.3f} |",
        "",
        (
            f"ML {'beats' if d_acc > 0 else 'does not beat'} the baseline by "
            f"{100 * d_acc:+.1f} accuracy points "
            f"({ml['macro_f1'] - r['macro_f1']:+.3f} macro-F1)."
        ),
        "",
        "## Recall per class",
        "",
        "| Class | Rules | ML |",
        "|---|---|---|",
        *[f"| {c} | {_pct(r['recall'][c])} | {_pct(ml['recall'][c])} |" for c in FAULTS],
        "",
        "## Most frequent confusions (true -> predicted, count)",
        "",
        "Rules: " + "; ".join(f"{a} -> {b} ({n})" for a, b, n in m["top_confusions_rules"]),
        "",
        "ML: " + "; ".join(f"{a} -> {b} ({n})" for a, b, n in m["top_confusions_ml"]),
        "",
        "## Feature importance (permutation, validation set, drop in macro-F1)",
        "",
        *[f"- {f}: {mean:.3f} ± {std:.3f}" for f, mean, std in m["importance"]],
        "",
        "## Ten most confusing test cases",
        "",
        "| Scenario | True | ML | Rules | ML p(true) |",
        "|---|---|---|---|---|",
        *[f"| {c['scenario']} | {c['true']} | {c['ml']} | {c['rules']} | {c['p_true']:.3f} |"
          for c in m["confusing_cases"]],
        "",
        "Figures: confusion.png, importance.png, confusing_cases.png.",
        "",
    ]
    return "\n".join(lines)
