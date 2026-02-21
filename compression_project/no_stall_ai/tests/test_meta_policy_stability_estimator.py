from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_stability_estimator import (
    compute_meta_policy_stability_index,
)


def test_meta_policy_stability_estimator_range_and_trend() -> None:
    stable_history = [
        {
            "meta_policy_drift": {"avg_drift": 0.01, "drift_accel": 0.002, "variance": 0.001},
            "meta_policy_regime": "Stable",
            "meta_policy_transition_intensity": {
                "transition_rate": 0.02,
                "avg_transition_strength": 0.05,
            },
        }
        for _ in range(20)
    ]
    unstable_history = [
        {
            "meta_policy_drift": {"avg_drift": 0.12, "drift_accel": 0.05, "variance": 0.08},
            "meta_policy_regime": "Unstable",
            "meta_policy_transition_intensity": {
                "transition_rate": 0.30,
                "avg_transition_strength": 0.35,
            },
        }
        for _ in range(20)
    ]

    stable = compute_meta_policy_stability_index(stable_history)
    unstable = compute_meta_policy_stability_index(unstable_history)

    assert 0.0 <= stable <= 1.0
    assert 0.0 <= unstable <= 1.0
    assert stable > unstable
