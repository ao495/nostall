from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_transition_forecast import (
    forecast_next_transition,
)
from no_stall_ai.no_stall.codegen.meta_policy_forecast_bridge import (
    combine_forecast_signals,
)


def test_meta_policy_transition_forecast_output_shape() -> None:
    history = []
    for i in range(24):
        history.append(
            {
                "meta_policy_drift": {"avg_drift": 0.02 + (i * 0.002), "drift_accel": 0.005},
                "meta_policy_regime": "Adaptive" if i > 8 else "Stable",
                "meta_policy_stability_score": max(0.1, 0.85 - (i * 0.01)),
                "meta_policy_phase": "Adaptive Expansion" if i > 8 else "Converging",
                "meta_policy_transition_intensity": {
                    "avg_transition_strength": 0.10 + (i * 0.004),
                    "transition_rate": 0.05 + (i * 0.003),
                },
                "meta_policy_transitions": {
                    "transition_points": (
                        [{"reasons": [{"type": "regime_shift"}], "strength": 0.4}] if i in {10, 18} else []
                    )
                },
            }
        )

    out = forecast_next_transition(history)
    assert 0.0 <= float(out["next_transition_prob"]) <= 1.0
    assert int(out["predicted_time_horizon"]) >= 1
    assert out["predicted_transition_type"] in {"regime_shift", "drift_spike", "stability_crash"}

    merged = combine_forecast_signals(0.72, out)
    assert 0.0 <= float(merged["global_forecast_score"]) <= 1.0
    assert merged["primary_driver"] in {"meta_policy", "e5_forecast"}
