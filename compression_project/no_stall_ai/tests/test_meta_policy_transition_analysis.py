from __future__ import annotations

from no_stall_ai.no_stall.analysis.structure_weight_analysis import summarize_meta_policy_transitions


def test_meta_policy_transition_summary() -> None:
    rows = [
        {
            "meta_policy_transitions": {
                "transition_points": [
                    {
                        "t": 3,
                        "strength": 0.6,
                        "reasons": [{"type": "regime_shift"}, {"type": "drift_spike"}],
                    }
                ]
            },
            "meta_policy_phase": "Adaptive Expansion",
            "meta_policy_transition_intensity": {
                "transition_rate": 0.2,
                "avg_transition_strength": 0.5,
                "phase_histogram": {"Adaptive Expansion": 1},
            },
        },
        {
            "meta_policy_transitions": {"transition_points": []},
            "meta_policy_phase": "Converging",
            "meta_policy_transition_intensity": {
                "transition_rate": 0.1,
                "avg_transition_strength": 0.2,
                "phase_histogram": {"Converging": 1},
            },
        },
    ]
    out = summarize_meta_policy_transitions(rows)
    assert out["total_transition_points"] == 1
    assert out["transition_type_frequency"].get("regime_shift", 0) == 1
    assert out["transition_rate_avg"] is not None
    assert out["avg_transition_strength"] is not None
    assert out["latest_phase"] == "Converging"

