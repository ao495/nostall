from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_optimizer_stability import (
    compute_optimizer_stability_metrics,
)


def test_optimizer_stability_metrics_state_and_values() -> None:
    history = [
        {
            "meta_policy_optimizer_loss": 0.30,
            "meta_policy_optimizer_update_norm": 0.02,
            "meta_policy_optimizer_param_norm": 1.10,
            "meta_policy_mode_bias_v0_9": 0.03,
            "score_after_meta_policy_v0_9": 1.20,
        },
        {
            "meta_policy_optimizer_loss": 0.28,
            "meta_policy_optimizer_update_norm": 0.018,
            "meta_policy_optimizer_param_norm": 1.08,
            "meta_policy_mode_bias_v0_9": 0.028,
            "score_after_meta_policy_v0_9": 1.18,
        },
    ]

    out = compute_optimizer_stability_metrics(
        history,
        grad_norm=0.25,
        update_norm=0.015,
        param_norm=1.05,
        mode_bias_v09=0.026,
        score_after_v09=1.17,
        base_lr=0.03,
        global_stability=0.90,
        alpha=0.25,
        window=16,
    )

    assert out["optimizer_stability_state"] == "Stable"
    assert 0.0 <= float(out["effective_lr"]) <= 0.03
    assert out["smoothed_update_norm"] is not None
    assert out["smoothed_param_norm"] is not None
