"""Explainer video: case-study chamber and its diagnosis."""

import os
from pathlib import Path

import pytest

from vld import faults, simulate
from vld.generate import run_scenario
from vld.video.case import default_params, diagnose_case, small_run_numbers

if "VLD_RESULTS_DIR" not in os.environ:
    from dotenv import find_dotenv, load_dotenv

    load_dotenv(find_dotenv(usecwd=True))
MODEL = Path(os.environ.get("VLD_RESULTS_DIR", "missing")) / "full-10k" / "model.joblib"


def test_default_params_reproduce_default_system() -> None:
    a = simulate.pumpdown(faults.build_system(default_params()), t_end=1800).p[-1]
    b = simulate.pumpdown(simulate.default_system(), t_end=1800).p[-1]
    assert a == pytest.approx(b, rel=1e-6)


def test_leak_params_raise_ror_by_q_over_v() -> None:
    q = 2e-5
    normal = run_scenario(default_params(), None)["ror_p"]
    leak = run_scenario(default_params(q_leak=q), None)["ror_p"]
    span = 300.0
    extra = (leak[-1] - leak[0] - (normal[-1] - normal[0])) / span
    assert extra == pytest.approx(q / default_params()["volume"], rel=0.02)


@pytest.mark.skipif(not MODEL.is_file(), reason="needs results/full-10k/model.joblib")
def test_diagnose_case_returns_known_labels() -> None:
    out = diagnose_case(default_params(q_leak=2e-5), MODEL)
    assert out["ml_label"] in faults.FAULTS and out["rules_label"] in faults.FAULTS
    assert 0.0 <= out["ml_p"] <= 1.0


def test_small_run_numbers_parse_vld_diagnose_output() -> None:
    text = ("Rule baseline     : accuracy 62.5 %, macro-F1 0.596\n"
            "Gradient boosting : accuracy 89.5 %, macro-F1 0.892\n")
    assert small_run_numbers(text) == {"rules_accuracy": "62.5 %", "ml_accuracy": "89.5 %"}


def test_small_run_numbers_reject_other_text() -> None:
    with pytest.raises(ValueError):
        small_run_numbers("nothing here")
