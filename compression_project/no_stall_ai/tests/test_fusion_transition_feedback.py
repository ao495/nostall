from __future__ import annotations

from no_stall_ai.no_stall.codegen.fusion_transition_detector import (
    compute_transition_prior,
    detect_fusion_transitions,
)


def test_compute_transition_prior_nonzero_when_transition_exists() -> None:
    timeline = [
        {"bucket": "2026-02-10", "top_combo": "a|x|t1", "count": 5, "success_rate": 0.70},
        {"bucket": "2026-02-11", "top_combo": "a|x|t1", "count": 6, "success_rate": 0.72},
        {"bucket": "2026-02-12", "top_combo": "b|y|t2", "count": 11, "success_rate": 0.95},
    ]
    transitions = detect_fusion_transitions(timeline)["fusion_transitions"]
    assert transitions
    meta = compute_transition_prior(timeline)
    assert float(meta["transition_prior"]) > 0.0
    assert float(meta["transition_strength"]) > 0.0

