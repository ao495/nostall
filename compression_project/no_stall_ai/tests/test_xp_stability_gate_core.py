from __future__ import annotations

from no_stall_ai.no_stall.codegen.xp_stability_gate import (
    compute_xp_stability,
    gate_xp_alpha,
    gate_xp_boost,
    gate_xp_decay,
)


def test_xp_stability_and_gates_ranges() -> None:
    stability = compute_xp_stability(
        {
            "global_stability": 0.8,
            "drift": 0.1,
            "forecast_stability": 0.9,
            "volatility": 0.1,
            "xp_variance": 0.05,
        }
    )
    assert 0.0 <= stability <= 1.0

    alpha_g = gate_xp_alpha(0.2, stability)
    decay_g = gate_xp_decay(0.9, stability)
    boost_g = gate_xp_boost(0.03, stability)

    assert 0.0 <= alpha_g <= 1.0
    assert 0.0 <= decay_g <= 1.0
    assert -1.0 <= boost_g <= 1.0

