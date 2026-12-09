from __future__ import annotations

from no_stall.strategy_meta_stability_evaluator_v01 import (
    evaluate_strategy_meta_stability_v01,
)


def _row(
    *,
    persistence_ratio: float,
    movement: str,
    diverging: int,
) -> dict:
    return {
        "version": "strategy_meta_trend_history_v01",
        "timestamp": "2026-05-09T00:00:00+00:00",
        "version_tag": "resident-layer-v2.11",
        "meta_assessment_frequency": {"diverging": diverging},
        "dominant_strategy_persistence": {
            "dominant_strategy_id": "improving",
            "persistence_count": 3,
            "persistence_ratio": persistence_ratio,
        },
        "long_term_drift_movement": {"movement": movement},
    }


def test_evaluate_strategy_meta_stability_v01_marks_sustained_convergence_highly_stable() -> None:
    result = evaluate_strategy_meta_stability_v01(
        [
            _row(persistence_ratio=0.8, movement="decreasing", diverging=0),
            _row(persistence_ratio=0.9, movement="flat", diverging=0),
        ]
    )
    assert result["version"] == "strategy_meta_stability_evaluator_v01"
    assert result["stability_assessment"] == "highly_stable"
    assert "high persistence" in result["stability_reason"]


def test_evaluate_strategy_meta_stability_v01_marks_improving_persistence_gradual() -> None:
    result = evaluate_strategy_meta_stability_v01(
        [
            _row(persistence_ratio=0.4, movement="decreasing", diverging=1),
            _row(persistence_ratio=0.7, movement="flat", diverging=1),
        ]
    )
    assert result["stability_assessment"] == "gradually_stabilizing"
    assert "persistence improves" in result["stability_reason"]


def test_evaluate_strategy_meta_stability_v01_marks_increasing_divergence_unstable() -> None:
    result = evaluate_strategy_meta_stability_v01(
        [
            _row(persistence_ratio=0.8, movement="decreasing", diverging=0),
            _row(persistence_ratio=0.7, movement="increasing", diverging=2),
        ]
    )
    assert result["stability_assessment"] == "unstable"
    assert "diverging signals increased" in result["stability_reason"]


def test_evaluate_strategy_meta_stability_v01_marks_single_row_insufficient_data() -> None:
    result = evaluate_strategy_meta_stability_v01(
        [_row(persistence_ratio=0.8, movement="decreasing", diverging=0)]
    )
    assert result["stability_assessment"] == "insufficient_data"
    assert "fewer than two" in result["stability_reason"]


def test_strategy_meta_stability_evaluator_v01_does_not_emit_deployment_fields() -> None:
    result = evaluate_strategy_meta_stability_v01(
        [
            _row(persistence_ratio=0.8, movement="decreasing", diverging=0),
            _row(persistence_ratio=0.9, movement="flat", diverging=0),
        ]
    )
    assert "strategy_deployment" not in result
    assert "adoption_result" not in result
    assert "rule_update" not in result
    assert "execution_result" not in result
    assert "mutation" not in result
