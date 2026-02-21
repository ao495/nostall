from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_optimizer_convergence import (
    apply_convergence_correction,
    classify_convergence_index,
    compute_convergence_index,
    convergence_payload,
)


def test_meta_policy_optimizer_convergence_core() -> None:
    idx = compute_convergence_index(
        optimizer_stability_state="Stable",
        meta_policy_stability_index=0.9,
        meta_policy_drift=0.05,
    )
    assert 0.0 <= idx <= 1.0
    cls = classify_convergence_index(idx)
    assert cls in {"Stable", "Mild", "Drift"}

    corr = apply_convergence_correction(
        effective_lr=0.03,
        momentum=1.0,
        decay=1.0,
        convergence_index=idx,
    )
    assert 0.0 <= float(corr["effective_lr_v1_3"]) <= 1.0
    assert 0.0 <= float(corr["momentum_v1_3"]) <= 1.0
    assert 0.0 <= float(corr["decay_v1_3"]) <= 1.5

    payload = convergence_payload(
        optimizer_stability_state="Mild-drift",
        meta_policy_stability_index=0.7,
        meta_policy_drift=0.2,
        effective_lr=0.02,
        momentum=1.0,
        decay=1.0,
    )
    assert "meta_policy_convergence_index" in payload
    assert "meta_policy_convergence_class" in payload
    assert "optimizer_convergence_correction" in payload
