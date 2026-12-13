"""Phase 3: curve features."""

import numpy as np
import pytest

from vld import faults, features, generate

T_ROR = np.arange(0.0, 301.0)


def test_time_to_interpolates_in_log_pressure() -> None:
    t = np.array([0.0, 10.0, 20.0])
    p = np.array([100.0, 10.0, 1.0])
    assert features.time_to(t, p, 10.0) == pytest.approx(10.0)
    assert features.time_to(t, p, np.sqrt(10.0)) == pytest.approx(15.0)
    assert np.isnan(features.time_to(t, p, 0.1))


def test_linear_ror_features() -> None:
    p = 1e-3 + 2e-5 * T_ROR
    f = features.ror_features(T_ROR, p)
    assert f["log_ror_slope0"] == pytest.approx(np.log10(2e-5), abs=1e-6)
    assert f["ror_slope_ratio"] == pytest.approx(1.0, abs=1e-6)
    assert f["ror_levelling"] == pytest.approx(1.0, abs=1e-6)
    assert f["ror_curvature"] == pytest.approx(0.0, abs=1e-6)


def test_levelling_ror_features() -> None:
    p = 1e-3 + 5e-3 * (1 - np.exp(-T_ROR / 100.0))
    f = features.ror_features(T_ROR, p)
    assert f["ror_slope_ratio"] < 0.2
    assert f["ror_levelling"] < 0.4
    assert f["ror_curvature"] < -0.5


def test_extract_features_one_row_per_scenario(tmp_path) -> None:
    generate.generate(n=12, seed=4, out=tmp_path / "run", workers=1, progress=False)
    df, man = generate.load(tmp_path / "run")
    x = features.extract(df, man)
    assert list(x.columns) == features.FEATURES
    assert len(x) == 12
    assert x["t_13Pa"].notna().all()


def test_ror_slope_matches_leak_rate_for_a_real_leak() -> None:
    params = faults.sample_params(np.random.default_rng(3), "real_leak")
    curves = generate.run_scenario(params, rng=None)
    f = features.ror_features(T_ROR, curves["ror_p"])
    q_total_over_v = params["q_leak"] / params["volume"]
    # Initial slope >= Q_leak/V (outgassing adds to it) and within a factor 3 for a big leak.
    slope = 10 ** f["log_ror_slope0"]
    assert slope >= 0.99 * q_total_over_v
    if params["q_leak"] > 5e-6:
        assert slope < 3 * q_total_over_v


def _features_of(label: str, seed: int, **override) -> dict:
    import pandas as pd

    params = {**faults.sample_params(np.random.default_rng(seed), label), **override}
    curves = generate.run_scenario(params, rng=None)
    df = pd.DataFrame([{**params, "pd_p": curves["pd_p"], "ror_p": curves["ror_p"]}])
    man = {"pd_t": list(curves["pd_t"]), "ror_t": list(T_ROR)}
    return features.extract(df, man).iloc[0].to_dict()


def test_speed_ratio_is_about_one_for_a_healthy_pump() -> None:
    for seed in range(3):
        assert abs(_features_of("normal", seed)["log_speed_ratio"]) < 0.1


def test_speed_ratio_drops_for_a_weak_turbo() -> None:
    f = _features_of("degraded_pump", 0, fault_stage=1, speed_factor=0.3)
    assert f["log_speed_ratio"] < -0.3


def test_normalized_roughing_time_flags_a_weak_roughing_pump() -> None:
    healthy = _features_of("normal", 1)
    weak = _features_of("degraded_pump", 1, fault_stage=0, speed_factor=0.3)
    assert weak["t_1kPa_norm"] > 2 * healthy["t_1kPa_norm"]
    assert 3.5 < healthy["t_1kPa_norm"] < 7  # ideal ln(1e5/1e3) = 4.6 time constants
