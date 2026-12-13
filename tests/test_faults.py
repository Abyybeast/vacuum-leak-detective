"""Phase 2: fault library and parameter sampling."""

import numpy as np
import pytest

from vld import faults, generate


def test_six_fault_classes() -> None:
    assert faults.FAULTS == [
        "normal", "real_leak", "high_outgassing", "virtual_leak", "degraded_pump", "restriction",
    ]


@pytest.mark.parametrize("label", faults.FAULTS)
def test_sampling_is_reproducible_and_builds_a_system(label) -> None:
    a = faults.sample_params(np.random.default_rng(7), label)
    b = faults.sample_params(np.random.default_rng(7), label)
    assert a == b
    assert a["label"] == label
    system = faults.build_system(a)
    assert system.chamber.volume == a["volume"]


def test_fault_parameters_are_in_their_ranges() -> None:
    rng = np.random.default_rng(0)
    for _ in range(50):
        normal = faults.sample_params(rng, "normal")
        assert normal["q_leak"] <= 1e-9 and normal["v_trap"] == 0.0
        assert normal["speed_factor"] == 1.0 and normal["conductance_factor"] == 1.0
        leak = faults.sample_params(rng, "real_leak")
        assert 5e-7 <= leak["q_leak"] <= 5e-5
        pump = faults.sample_params(rng, "degraded_pump")
        assert 0.2 <= pump["speed_factor"] <= 0.7 and pump["fault_stage"] in (0, 1)
        restr = faults.sample_params(rng, "restriction")
        assert 0.05 <= restr["conductance_factor"] <= 0.3 and restr["fault_stage"] in (0, 1)
        virt = faults.sample_params(rng, "virtual_leak")
        assert virt["v_trap"] > 0 and virt["c_virtual"] > 0


def _ror_slope_ratio(label: str, seed: int) -> float:
    """Noise-free RoR: slope over the last 60 s divided by slope over the first 60 s."""
    params = faults.sample_params(np.random.default_rng(seed), label)
    curves = generate.run_scenario(params, rng=None)  # rng=None: no gauge noise
    p = curves["ror_p"]
    return (p[-1] - p[-61]) / (p[60] - p[0])


@pytest.mark.parametrize("seed", range(5))
def test_real_leak_ror_is_close_to_linear(seed) -> None:
    assert _ror_slope_ratio("real_leak", seed) > 0.85


def test_virtual_leak_ror_levels_off_as_a_class() -> None:
    # Classes overlap on purpose (a slow virtual leak looks almost normal), so the check is on
    # the class median, not on every scenario.
    virtual = np.median([_ror_slope_ratio("virtual_leak", s) for s in range(15)])
    leak = np.median([_ror_slope_ratio("real_leak", s) for s in range(15)])
    assert virtual < 0.75
    assert virtual < leak - 0.15
