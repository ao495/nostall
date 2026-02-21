from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_optimizer_stability import (
    apply_coherence_anchor,
    compute_effective_lr,
    smooth_series,
    smooth_value,
)


def test_optimizer_stability_smoothing_and_lr() -> None:
    assert smooth_value(None, 1.2, alpha=0.25) == 1.2
    assert abs(smooth_value(1.0, 2.0, alpha=0.25) - 1.25) < 1e-9
    series = smooth_series([1.0, 2.0, 3.0], alpha=0.25)
    assert len(series) == 3
    assert series[0] == 1.0
    assert series[-1] > series[1] > series[0]

    lr = compute_effective_lr(base_lr=0.03, drift_sigma=0.10)
    assert 0.0 <= lr <= 0.03
    assert abs(lr - 0.027) < 1e-9


def test_optimizer_stability_coherence_anchor() -> None:
    corrected, mag = apply_coherence_anchor(
        param=1.20,
        stable_mean=1.00,
        coherence_state="coherent",
        self_audit_state="Balanced_policy",
        anchor_lambda=0.05,
    )
    assert corrected < 1.20
    assert mag > 0.0

    untouched, mag2 = apply_coherence_anchor(
        param=1.20,
        stable_mean=1.00,
        coherence_state="mixed",
        self_audit_state="Balanced_policy",
        anchor_lambda=0.05,
    )
    assert untouched == 1.20
    assert mag2 == 0.0
