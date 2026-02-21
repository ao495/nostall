from __future__ import annotations

from no_stall_ai.no_stall.codegen.pattern_drift_forecast import compute_pattern_drift


def test_compute_pattern_drift_negative_when_declining() -> None:
    history = [
        {"pattern_id": "p1", "stability_score": 0.9},
        {"pattern_id": "p1", "stability_score": 0.85},
        {"pattern_id": "p1", "stability_score": 0.4},
        {"pattern_id": "p1", "stability_score": 0.3},
    ]
    out = compute_pattern_drift(history, window=4)
    assert "p1" in out
    assert float(out["p1"]) < -0.15


def test_compute_pattern_drift_positive_when_improving() -> None:
    history = [
        {"pattern_id": "p2", "stability_score": 0.4},
        {"pattern_id": "p2", "stability_score": 0.5},
        {"pattern_id": "p2", "stability_score": 0.7},
        {"pattern_id": "p2", "stability_score": 0.8},
    ]
    out = compute_pattern_drift(history, window=4)
    assert "p2" in out
    assert float(out["p2"]) > 0.15
