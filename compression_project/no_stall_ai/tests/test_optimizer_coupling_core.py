from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_optimizer_coupling import (
    compute_optimizer_coupling_effect,
    compute_optimizer_direction_bias,
    optimizer_coupling_payload,
    select_optimizer_mode,
)


def test_optimizer_coupling_core_modes_and_bias() -> None:
    m = select_optimizer_mode("Converging", "Stable")
    assert m["mode"] == "adam_like"

    m2 = select_optimizer_mode("Turbulent", "High-drift")
    assert m2["mode"] == "lr_hard_clamp"

    bias = compute_optimizer_direction_bias([0.2, -0.1, 0.3, 0.0, 0.1])
    assert -0.05 <= bias <= 0.05

    eff = compute_optimizer_coupling_effect(
        meta_policy_phase="Adaptive Expansion",
        fingerprint=[0.1] * 10,
        optimizer_metrics={"effective_lr": 0.03, "optimizer_stability_state": "Mild-drift"},
    )
    assert eff["optimizer_mode"] in {"momentum_boost", "adam_like", "decay_boost", "lr_hard_clamp"}
    assert -0.02 <= float(eff["optimizer_coupling_effect"]) <= 0.02

    payload = optimizer_coupling_payload(
        meta_policy_phase="Adaptive Expansion",
        fingerprint=[0.1] * 10,
        optimizer_metrics={"effective_lr": 0.03, "optimizer_stability_state": "Mild-drift"},
        stability_score=0.8,
    )
    assert "meta_policy_stability_feedback" in payload
    assert 0.0 <= float(payload["meta_policy_stability_feedback"]) <= 1.0
