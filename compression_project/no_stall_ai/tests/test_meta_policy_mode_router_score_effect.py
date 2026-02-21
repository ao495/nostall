from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_mode_router import compute_mode_bias


def test_meta_policy_mode_router_score_effect() -> None:
    base = 1.1
    bias = compute_mode_bias("Adaptive", "Adaptive Expansion", 0.7)
    after = base * (1.0 + bias)

    assert 0.0 <= bias <= 0.05
    assert after >= base
