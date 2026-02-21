from __future__ import annotations

from no_stall_ai.no_stall.codegen.global_stability_pass import (
    classify_global_stability,
    compute_global_stability,
)


def test_compute_global_stability_bounds() -> None:
    score = compute_global_stability(
        {
            "fusion_stability_index": 0.8,
            "temporal_weight_stability": 0.7,
            "drift_volatility": 0.2,
            "forecast_stability": 0.9,
        }
    )
    assert 0.0 <= score <= 1.0


def test_classify_global_stability_thresholds() -> None:
    assert classify_global_stability(0.8) == "Stable"
    assert classify_global_stability(0.6) == "Moderate"
    assert classify_global_stability(0.4) == "Cautious"
