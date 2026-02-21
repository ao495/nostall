from __future__ import annotations

from no_stall_ai.no_stall.codegen.distribution_xp_adaptation import (
    apply_xp_adaptation,
    compute_xp_alpha,
    compute_xp_decay,
)


def test_xp_adaptation_value_ranges() -> None:
    alpha = compute_xp_alpha(global_stability=0.8, drift=0.1, volatility=0.2)
    decay = compute_xp_decay(stability=0.8, forecast_stability=0.9)
    assert 0.03 <= alpha <= 0.30
    assert 0.80 <= decay <= 0.97

    xp = apply_xp_adaptation(xp=0.1, reward=0.02, alpha=alpha, decay=decay)
    assert -1.0 <= xp <= 1.0

