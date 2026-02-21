from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_influence_engine import (
    compute_meta_policy_influence,
    route_influence_to_distribution,
    route_influence_to_score,
    scale_influence,
)


def test_meta_policy_influence_core_range_and_routing() -> None:
    raw = compute_meta_policy_influence(
        stability_index=0.82,
        forecast_score=0.75,
        drift_avg=0.04,
        phase="Adaptive Expansion",
    )
    assert 0.0 <= raw <= 1.0

    scale = scale_influence("Adaptive Expansion", stability=0.82, drift=0.04, forecast=0.75)
    assert 0.005 <= scale <= 0.02

    routed = route_influence_to_distribution(
        scale,
        {"mini_policy_bias": 0.015, "step_policy_bias": 0.01, "mode_bias": 0.005},
    )
    assert routed["mini_policy_bias"] >= 0.0
    assert routed["step_policy_bias"] >= 0.0
    assert routed["mode_bias"] >= 0.0

    score_influence = route_influence_to_score(scale)
    assert 0.0 <= score_influence <= 0.02
