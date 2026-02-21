from __future__ import annotations

from no_stall_ai.no_stall.codegen.fusion_transition_detector import detect_fusion_transitions


def test_fusion_transition_detector_combo_and_success_shift() -> None:
    timeline = [
        {"bucket": "2026-02-10", "top_combo": "a|x|t1", "count": 5, "success_rate": 0.70},
        {"bucket": "2026-02-11", "top_combo": "a|x|t1", "count": 6, "success_rate": 0.72},
        {"bucket": "2026-02-12", "top_combo": "b|y|t2", "count": 6, "success_rate": 0.92},
    ]
    out = detect_fusion_transitions(timeline, min_delta=0.12, min_count_jump=4.0)
    transitions = out["fusion_transitions"]
    assert len(transitions) == 1
    assert transitions[0]["reason"] == ["combo_shift", "success_shift"]


def test_fusion_transition_detector_noise_only() -> None:
    timeline = [
        {"bucket": "2026-02-10", "top_combo": "a|x|t1", "count": 5, "success_rate": 0.70},
        {"bucket": "2026-02-11", "top_combo": "a|x|t1", "count": 6, "success_rate": 0.71},
        {"bucket": "2026-02-12", "top_combo": "a|x|t1", "count": 7, "success_rate": 0.72},
    ]
    out = detect_fusion_transitions(timeline, min_delta=0.12, min_count_jump=4.0)
    assert out["fusion_transitions"] == []


def test_fusion_transition_detector_single_rule_not_transition() -> None:
    timeline = [
        {"bucket": "2026-02-10", "top_combo": "a|x|t1", "count": 5, "success_rate": 0.70},
        {"bucket": "2026-02-11", "top_combo": "b|x|t1", "count": 5, "success_rate": 0.71},
    ]
    out = detect_fusion_transitions(timeline, min_delta=0.12, min_count_jump=4.0)
    assert out["fusion_transitions"] == []

