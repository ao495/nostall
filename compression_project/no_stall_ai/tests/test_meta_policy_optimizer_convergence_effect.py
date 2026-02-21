from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_optimizer_convergence import convergence_payload


def test_meta_policy_optimizer_convergence_effect_bounds() -> None:
    lo = convergence_payload(
        optimizer_stability_state="High-drift",
        meta_policy_stability_index=0.3,
        meta_policy_drift=0.7,
        effective_lr=0.03,
        momentum=1.0,
        decay=1.0,
    )
    hi = convergence_payload(
        optimizer_stability_state="Stable",
        meta_policy_stability_index=0.95,
        meta_policy_drift=0.02,
        effective_lr=0.03,
        momentum=1.0,
        decay=1.0,
    )

    lo_idx = float(lo["meta_policy_convergence_index"])
    hi_idx = float(hi["meta_policy_convergence_index"])
    assert 0.0 <= lo_idx <= 1.0
    assert 0.0 <= hi_idx <= 1.0
    assert hi_idx >= lo_idx

    lo_corr = float(lo["optimizer_convergence_correction"])
    hi_corr = float(hi["optimizer_convergence_correction"])
    assert 0.90 <= lo_corr <= 1.0
    assert 0.90 <= hi_corr <= 1.0
