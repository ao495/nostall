from __future__ import annotations


def compute_policy_distribution(propagation_bias: float | int | None) -> dict[str, float]:
    """Map propagation bias (0.00-0.04) into tiny policy-level biases.

    The distribution intentionally stays very small to avoid destabilizing
    existing E5/E6 scoring behavior.
    """
    try:
        p = float(propagation_bias)
    except (TypeError, ValueError):
        p = 0.0

    if p < 0.01:
        return {
            "mini_policy_bias": 0.0,
            "step_policy_bias": 0.0,
            "mode_bias": 0.0,
        }
    if p < 0.02:
        return {
            "mini_policy_bias": 0.01,
            "step_policy_bias": 0.005,
            "mode_bias": 0.0,
        }
    if p < 0.03:
        return {
            "mini_policy_bias": 0.015,
            "step_policy_bias": 0.01,
            "mode_bias": 0.005,
        }
    return {
        "mini_policy_bias": 0.02,
        "step_policy_bias": 0.015,
        "mode_bias": 0.01,
    }

