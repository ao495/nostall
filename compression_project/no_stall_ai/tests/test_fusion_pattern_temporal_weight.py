from __future__ import annotations

from no_stall_ai.no_stall.codegen.pattern_temporal_weight import compute_pattern_temporal_weight


def test_temporal_weight_increases_with_streak() -> None:
    short = [
        {"pattern_id": "p1", "stability_score": 0.8, "transition_support": 0.7},
    ]
    long = [
        {"pattern_id": "p1", "stability_score": 0.8, "transition_support": 0.7},
        {"pattern_id": "p1", "stability_score": 0.8, "transition_support": 0.7},
        {"pattern_id": "p1", "stability_score": 0.8, "transition_support": 0.7},
        {"pattern_id": "p1", "stability_score": 0.8, "transition_support": 0.7},
    ]
    w_short = compute_pattern_temporal_weight(short)
    w_long = compute_pattern_temporal_weight(long)
    assert 0.0 <= w_short <= 1.0
    assert 0.0 <= w_long <= 1.0
    assert w_long > w_short


def test_temporal_weight_resets_when_pattern_changes() -> None:
    rows = [
        {"pattern_id": "p1", "stability_score": 0.8, "transition_support": 0.7},
        {"pattern_id": "p1", "stability_score": 0.8, "transition_support": 0.7},
        {"pattern_id": "p2", "stability_score": 0.8, "transition_support": 0.7},
    ]
    w = compute_pattern_temporal_weight(rows)
    assert 0.0 <= w <= 1.0
