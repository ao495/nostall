from __future__ import annotations

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import _build_parallel_multi_compare_rows


def test_scheduler_dashboard_gene_threshold_v231_changes_gene_label() -> None:
    profiles = [
        {
            "profile": "regulation_heavy",
            "composite_score": 0.845,
            "selected_score": 0.861,
            "insight_status": "healthy",
            "insight_flags": [],
            "winner_contributions": {
                "policy_net": 0.030,
                "evolution_net": 0.020,
                "civilization_trend_net": 0.015,
                "driver_affinity_net": 0.010,
            },
        }
    ]

    default_rows = _build_parallel_multi_compare_rows(
        profiles,
        {"neutral_epsilon": 0.005, "combo_threshold": 0.01, "heavy_threshold": 0.02},
    )
    assert "policy+evolution" in default_rows

    strict_rows = _build_parallel_multi_compare_rows(
        profiles,
        {"neutral_epsilon": 0.005, "combo_threshold": 0.03, "heavy_threshold": 0.025},
    )
    assert "policy-heavy" in strict_rows

