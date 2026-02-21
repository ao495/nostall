from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_evolution_trigger_learning import (
    compute_evolution_reward,
    compute_evolved_trigger,
    update_evolution_trigger_xp,
)


def test_evolution_trigger_learning_core() -> None:
    reward_hi = compute_evolution_reward(
        success=True,
        drift=0.05,
        coherence_state="coherent",
        self_audit_state="Balanced_policy",
        convergence_index=0.9,
    )
    reward_lo = compute_evolution_reward(
        success=False,
        drift=0.6,
        coherence_state="divergent",
        self_audit_state="Overfit_policy",
        convergence_index=0.2,
    )
    assert reward_hi > reward_lo

    xp = update_evolution_trigger_xp(previous_xp=0.1, reward=reward_hi, alpha=0.2, decay=0.98)
    out = compute_evolved_trigger(trigger_raw=0.4, xp=xp, adjustment_scale=0.02)
    assert 0.0 <= float(out["evolution_trigger_raw"]) <= 1.0
    assert -0.03 <= float(out["evolution_trigger_adjustment"]) <= 0.03
    assert 0.0 <= float(out["evolution_trigger_final"]) <= 1.0
