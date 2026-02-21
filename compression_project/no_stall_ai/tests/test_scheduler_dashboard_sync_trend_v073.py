from __future__ import annotations

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import _build_github_sync_trend


def test_build_github_sync_trend_maps_status_scores() -> None:
    rows = [
        {"timestamp": "2026-02-14T00:00:00+00:00", "status": "pushed"},
        {"timestamp": "2026-02-15T00:00:00+00:00", "status": "no_changes"},
        {"timestamp": "2026-02-16T00:00:00+00:00", "status": "skipped"},
        {"timestamp": "2026-02-17T00:00:00+00:00", "status": "unknown"},
    ]
    trend = _build_github_sync_trend(rows, days=7)
    assert trend["statuses"] == ["pushed", "no_changes", "skipped", "unknown"]
    assert trend["values"] == [1.0, 0.7, 0.3, 0.0]
    assert len(trend["labels"]) == 4

