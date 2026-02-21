from __future__ import annotations

from no_stall_ai.no_stall.codegen.stability_propagation_distribution import (
    compute_policy_distribution,
)


def test_distribution_mapping_thresholds() -> None:
    assert compute_policy_distribution(0.0) == {
        "mini_policy_bias": 0.0,
        "step_policy_bias": 0.0,
        "mode_bias": 0.0,
    }
    assert compute_policy_distribution(0.015) == {
        "mini_policy_bias": 0.01,
        "step_policy_bias": 0.005,
        "mode_bias": 0.0,
    }
    assert compute_policy_distribution(0.025) == {
        "mini_policy_bias": 0.015,
        "step_policy_bias": 0.01,
        "mode_bias": 0.005,
    }
    assert compute_policy_distribution(0.04) == {
        "mini_policy_bias": 0.02,
        "step_policy_bias": 0.015,
        "mode_bias": 0.01,
    }

