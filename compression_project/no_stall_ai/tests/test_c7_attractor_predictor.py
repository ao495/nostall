from __future__ import annotations

from no_stall_ai.no_stall.map_kernel.attractor_predictor import predict_attractor_state


def test_c7_predict_growth() -> None:
    state = predict_attractor_state(
        drift_avg_5=0.15,
        explore_ratio=0.40,
        success_trend=0.10,
        rule_update_intensity=0.10,
    )
    assert state == "growth"


def test_c7_predict_collapse() -> None:
    state = predict_attractor_state(
        drift_avg_5=0.45,
        explore_ratio=0.40,
        success_trend=-0.20,
        rule_update_intensity=0.05,
    )
    assert state == "collapse"


def test_c7_predict_exploration() -> None:
    state = predict_attractor_state(
        drift_avg_5=0.20,
        explore_ratio=0.70,
        success_trend=0.00,
        rule_update_intensity=0.10,
    )
    assert state == "exploration"


def test_c7_predict_stability() -> None:
    state = predict_attractor_state(
        drift_avg_5=0.25,
        explore_ratio=0.50,
        success_trend=0.01,
        rule_update_intensity=0.05,
    )
    assert state == "stability"

