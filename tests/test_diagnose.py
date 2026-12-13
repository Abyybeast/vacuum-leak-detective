"""Phase 3: rule baseline, ML classifier and report."""

import json

import numpy as np
import pytest

from vld import diagnose, faults, features, generate


@pytest.fixture(scope="module")
def run_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("data") / "run"
    generate.generate(n=360, seed=21, out=out, workers=1, progress=False)
    return out


def test_split_is_stratified_and_disjoint(run_dir) -> None:
    df, _ = generate.load(run_dir)
    tr, va, te = diagnose.split(df["label"].to_numpy(), seed=0)
    assert len(set(tr) | set(va) | set(te)) == len(df)
    assert not (set(tr) & set(te)) and not (set(va) & set(te))
    counts = df["label"].iloc[te].value_counts()
    assert counts.min() == counts.max()  # balanced classes stay balanced


def test_rule_baseline_beats_chance_and_finds_clear_faults(run_dir) -> None:
    df, man = generate.load(run_dir)
    x = features.extract(df, man)
    y = df["label"].to_numpy()
    rules = diagnose.RuleBaseline().fit(x, y)
    pred = rules.predict(x)
    assert set(pred) <= set(faults.FAULTS)
    assert np.mean(pred == y) > 0.35  # chance is 1/6
    assert np.mean(pred[y == "normal"] == "normal") > 0.6


def test_run_writes_report_model_and_figures(run_dir, tmp_path) -> None:
    out = tmp_path / "results"
    metrics = diagnose.run(run_dir, out, seed=0)
    for name in ("metrics.json", "report.md", "confusion.png", "importance.png",
                 "confusing_cases.png", "model.joblib"):
        assert (out / name).exists(), name
    on_disk = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
    assert on_disk == metrics
    for method in ("rules", "ml"):
        assert 0 <= metrics[method]["accuracy"] <= 1
        assert 0 <= metrics[method]["macro_f1"] <= 1
    assert metrics["ml"]["accuracy"] > 1 / 3
    saved = diagnose.load_model(out / "model.joblib")
    assert saved["features"] == features.FEATURES
    assert "git_commit" in saved


def test_cli_diagnose(run_dir, tmp_path) -> None:
    from typer.testing import CliRunner

    from vld.cli import app

    out = tmp_path / "cli-results"
    res = CliRunner().invoke(app, ["diagnose", "--data", str(run_dir), "--out", str(out)])
    assert res.exit_code == 0, res.output
    assert "Gradient boosting" in res.output and "Rule baseline" in res.output
    assert (out / "report.md").exists()
