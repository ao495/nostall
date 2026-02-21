from __future__ import annotations

from no_stall_ai.no_stall.codegen.pattern_drift_forecast import forecast_stability


def test_forecast_stability_is_bounded() -> None:
    history = [
        {"stability_score": 0.6, "temporal_weight": 0.5, "drift": 0.0},
        {"stability_score": 0.7, "temporal_weight": 0.55, "drift": 0.05},
        {"stability_score": 0.8, "temporal_weight": 0.6, "drift": 0.08},
    ]
    val = forecast_stability(history, horizon=3)
    assert 0.0 <= val <= 1.0


def test_forecast_rises_with_positive_temporal_slope() -> None:
    low = [
        {"stability_score": 0.7, "temporal_weight": 0.4, "drift": 0.0},
        {"stability_score": 0.7, "temporal_weight": 0.4, "drift": 0.0},
        {"stability_score": 0.7, "temporal_weight": 0.4, "drift": 0.0},
    ]
    high = [
        {"stability_score": 0.7, "temporal_weight": 0.4, "drift": 0.0},
        {"stability_score": 0.7, "temporal_weight": 0.55, "drift": 0.02},
        {"stability_score": 0.7, "temporal_weight": 0.7, "drift": 0.04},
    ]
    low_val = forecast_stability(low, horizon=3)
    high_val = forecast_stability(high, horizon=3)
    assert high_val >= low_val
