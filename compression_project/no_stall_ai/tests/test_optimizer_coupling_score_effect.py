from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_optimizer_coupling import compute_optimizer_coupling_effect


def test_optimizer_coupling_effect_range() -> None:
    low = compute_optimizer_coupling_effect(
        meta_policy_phase="Turbulent",
        fingerprint=[-0.5] * 21,
        optimizer_metrics={"effective_lr": 0.005, "optimizer_stability_state": "High-drift"},
    )
    high = compute_optimizer_coupling_effect(
        meta_policy_phase="Converging",
        fingerprint=[0.5] * 21,
        optimizer_metrics={"effective_lr": 0.03, "optimizer_stability_state": "Stable"},
    )

    low_eff = float(low["optimizer_coupling_effect"])
    high_eff = float(high["optimizer_coupling_effect"])
    assert -0.02 <= low_eff <= 0.02
    assert -0.02 <= high_eff <= 0.02
