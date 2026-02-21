from __future__ import annotations

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import _build_parallel_integration_trend


def test_parallel_integration_trend_respects_window_days() -> None:
    rows = []
    for i in range(30):
        rows.append(
            {
                "timestamp": f"2026-02-{i+1:02d}T00:00:00+00:00",
                "integration_merges": i % 4,
                "pre_group_count": 10,
                "group_count": 8,
                "centroid_distance_mean_avg": 0.2,
                "centroid_distance_std_avg": 0.05,
            }
        )

    trend_7 = _build_parallel_integration_trend(rows, days=7)
    trend_30 = _build_parallel_integration_trend(rows, days=30)

    assert len(trend_7["labels"]) == 7
    assert len(trend_30["labels"]) == 30
    assert trend_7["labels"][-1] == trend_30["labels"][-1]

