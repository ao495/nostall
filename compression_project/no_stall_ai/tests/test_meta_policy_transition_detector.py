from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_transition_detector import (
    classify_transition_phase,
    detect_meta_policy_transitions,
    summarize_transition_intensity,
)


def test_meta_policy_transition_detection() -> None:
    history = [
        {
            "timestamp": "2026-02-10T12:00:00+00:00",
            "meta_policy_drift": {"avg_drift": 0.02},
            "meta_policy_regime": "Stable",
            "meta_policy_stability_score": 0.82,
        },
        {
            "timestamp": "2026-02-10T12:01:00+00:00",
            "meta_policy_drift": {"avg_drift": 0.03},
            "meta_policy_regime": "Adaptive",
            "meta_policy_stability_score": 0.79,
        },
        {
            "timestamp": "2026-02-10T12:02:00+00:00",
            "meta_policy_drift": {"avg_drift": 0.11},
            "meta_policy_regime": "Unstable",
            "meta_policy_stability_score": 0.47,
        },
    ]
    out = detect_meta_policy_transitions(history, window=30)
    points = out.get("transition_points", [])
    assert isinstance(points, list)
    assert len(points) >= 1
    phase = classify_transition_phase(avg_drift=0.09, stability_score=0.41, meta_policy_regime="Unstable")
    assert phase == "Turbulent"
    summary = summarize_transition_intensity(points, phases=["Stable", "Adaptive", "Unstable"], window=30)
    assert summary["transition_rate"] >= 0.0
    assert summary["avg_transition_strength"] >= 0.0

