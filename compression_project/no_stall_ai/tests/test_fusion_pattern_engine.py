from __future__ import annotations

from no_stall_ai.no_stall.codegen.multi_pattern_stability_engine import compute_stable_patterns


def test_compute_stable_patterns_top_n_and_score() -> None:
    clusters = [
        {
            "cluster_id": "c1",
            "size": 10,
            "density": 0.8,
            "avg_success_rate": 0.8,
            "dominant_modes": ["research_opt"],
            "dominant_causes": ["sigma_drop"],
        },
        {
            "cluster_id": "c2",
            "size": 8,
            "density": 0.4,
            "avg_success_rate": 0.6,
            "dominant_modes": ["creative_opt"],
            "dominant_causes": ["law_reject"],
        },
    ]
    transitions = [
        {"after": "research_opt|sigma_drop|t1", "reason": ["combo_shift", "success_shift"]},
        {"after": "research_opt|sigma_drop|t1", "reason": ["combo_shift", "count_shift"]},
        {"after": "creative_opt|law_reject|t2", "reason": ["combo_shift", "success_shift"]},
    ]
    out = compute_stable_patterns(
        clusters=clusters,
        transitions=transitions,
        stability_index=0.85,
        success_series=[0.70, 0.74, 0.76],
        top_n=3,
    )
    patterns = out["stable_patterns"]
    assert 1 <= len(patterns) <= 3
    assert patterns[0]["stability_score"] >= patterns[-1]["stability_score"]

