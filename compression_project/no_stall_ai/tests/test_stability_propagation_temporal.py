from __future__ import annotations

from no_stall_ai.no_stall.codegen.stability_propagation_temporal import (
    combine_distribution,
    compute_temporal_distribution,
)


def test_temporal_weight_clamped_in_range() -> None:
    history = [{"fusion_propagation_bias": 0.01}] * 10 + [{"fusion_propagation_bias": 0.04}] * 10
    out = compute_temporal_distribution(history, window=20)
    w = float(out["temporal_weight"])
    assert 0.0 <= w <= 1.0


def test_combine_distribution_scales_biases() -> None:
    base = {"mini_policy_bias": 0.02, "step_policy_bias": 0.01, "mode_bias": 0.005}
    out = combine_distribution(base, 0.0)
    assert abs(out["mini_policy_bias"] - 0.01) < 1e-9
    out2 = combine_distribution(base, 1.0)
    assert abs(out2["mini_policy_bias"] - 0.02) < 1e-9

