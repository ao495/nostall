from __future__ import annotations

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import _build_causal_evolution_map


def test_causal_evolution_map_basic() -> None:
    rows = [
        {
            "timestamp": "2026-02-18T10:00:00+00:00",
            "causal_evolution_bias": 0.10,
            "causal_speed_factor": 1.03,
            "causal_vector": {
                "score_stability": 0.11,
                "delta_drift": -0.04,
                "stability_rate": 0.06,
            },
            "mode": "normal",
        },
        {
            "timestamp": "2026-02-19T10:00:00+00:00",
            "causal_evolution_bias": -0.08,
            "causal_speed_factor": 0.97,
            "causal_vector": {
                "score_stability": -0.03,
                "delta_drift": 0.05,
                "stability_rate": -0.02,
            },
            "mode": "slowdown",
        },
    ]
    history = [
        {"date": "2026-02-18", "evolution_mode": "normal"},
        {"date": "2026-02-19", "evolution_mode": "slowdown"},
    ]
    m = _build_causal_evolution_map(rows, history, days=7)
    assert "entries" in m
    assert len(m["entries"]) == 2
    assert "causal_bias_avg_7d" in m
    assert "causal_speed_avg_7d" in m
    assert "vector_score_stability_avg_7d" in m
    assert "trend_bias_7d" in m
    assert len(m["trend_bias_7d"]) == 2

