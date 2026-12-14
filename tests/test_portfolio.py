import json
from pathlib import Path

import pytest

from vld import portfolio

MACHINES_MD = """# machines

## Benchmarks
| date | task type | machine | input size | duration | notes |
|---|---|---|---|---|---|
| 2026-12-13 | vld generate seed 1 (benchmark) | Mac | 1000 scenarios | 1.4 s | 11 workers |
| 2026-12-13 | vld generate seed 42 (full dataset) | Mac | 10000 scenarios | 8.7 s | 11 workers |

## Render benchmark (Blender)

| date | scene | mode | machine |
|---|---|---|---|
| 2026-12-14 | chamber | turntable | laptop |

## Split-render experiment

| date | frames | A laptop alone | B Mac alone | C both in parallel | split (laptop/Mac) | speed-up min(A,B)/C | notes |
|---|---|---|---|---|---|---|---|
| 2026-12-14 | 1-24 | 1428 s | 979 s | 600 s | 10/14 | 1.63x | example |
"""

ROOT = Path(__file__).resolve().parents[1]


def test_machine_numbers_reads_generation_and_split() -> None:
    m = portfolio.machine_numbers(MACHINES_MD)
    assert m["generate_10k_s"] == 8.7
    assert m["split"] == {"frames": "1-24", "laptop_s": 1428.0, "mac_s": 979.0,
                          "both_s": 600.0, "split": "10/14", "speedup": 1.63}


def test_machine_numbers_without_split_table() -> None:
    m = portfolio.machine_numbers(MACHINES_MD.split("## Split-render")[0])
    assert "split" not in m


def test_headline_leak_adds_q_over_v_to_the_ror_slope() -> None:
    case = portfolio.headline_case()
    extra = case["leak"]["ror_slope"] - case["normal"]["ror_slope"]
    # S_eff = 0 in the RoR test, so V dP/dt gains exactly Q_leak (O'Hanlon Ch. 10).
    assert extra == pytest.approx(case["q_leak"] / case["volume"], rel=0.02)
    assert case["leak"]["p_end"] > case["normal"]["p_end"]


def test_collect_formats_readme_values() -> None:
    metrics = {
        "data": {"n": 10000}, "split": {"test": 2000},
        "rules": {"accuracy": 0.6415, "macro_f1": 0.6194},
        "ml": {"accuracy": 0.877, "macro_f1": 0.8768,
               "recall": {"normal": 0.93, "real_leak": 0.7898}},
    }
    numbers = portfolio.collect(metrics, MACHINES_MD, portfolio.headline_case())
    r = numbers["readme"]
    assert r["n_scenarios"] == "10,000"
    assert r["rules_accuracy"] == "64.1 %"
    assert r["ml_accuracy"] == "87.7 %"
    assert r["ml_weakest"] == "real_leak (79.0 %"
    assert r["render_speedup"] == "1.63x"
    assert r["leak_rate"] == "2e-5 Pa·m³/s"


def test_readme_quotes_every_number_from_numbers_json() -> None:
    """Every value the README quotes must come from docs/media/numbers.json (made by
    `vld portfolio` from the results files), so the README cannot drift from the results."""
    numbers = json.loads((ROOT / "docs/media/numbers.json").read_text(encoding="utf-8"))
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    missing = [f"{k}={v!r}" for k, v in numbers["readme"].items() if v not in readme]
    assert not missing, f"README does not quote: {missing}"


def test_one_pager_numbers_match_numbers_json() -> None:
    numbers = json.loads((ROOT / "docs/media/numbers.json").read_text(encoding="utf-8"))
    page = (ROOT / "docs/one-pager.md").read_text(encoding="utf-8")
    keys = ["n_scenarios", "n_test", "ml_accuracy", "rules_accuracy", "ml_weakest",
            "generate_10k", "render_speedup"]
    missing = [k for k in keys if numbers["readme"].get(k, "<absent>") not in page]
    assert not missing, f"one-pager does not quote: {missing}"
