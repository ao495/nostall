from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_evolution_trigger_learning import (
    compute_evolved_trigger,
)


def test_evolution_trigger_learning_effect() -> None:
    base_score = 1.25
    low = compute_evolved_trigger(trigger_raw=0.35, xp=-0.5, adjustment_scale=0.02)
    high = compute_evolved_trigger(trigger_raw=0.35, xp=0.8, adjustment_scale=0.02)

    score_low = base_score * (1.0 + float(low["evolution_trigger_adjustment"]))
    score_high = base_score * (1.0 + float(high["evolution_trigger_adjustment"]))

    assert score_high >= score_low
    assert score_low > 0.0
    assert score_high > 0.0
