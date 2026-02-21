from __future__ import annotations

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import _build_github_sync_heatmap_cells


def test_sync_heatmap_status_to_color_classes() -> None:
    trend = {
        "labels": ["02-14", "02-15", "02-16", "02-17"],
        "statuses": ["pushed", "no_changes", "skipped", "unknown"],
        "values": [1.0, 0.7, 0.3, 0.0],
    }
    html = _build_github_sync_heatmap_cells(trend)
    assert "sync-heat-pushed" in html
    assert "sync-heat-nochanges" in html
    assert "sync-heat-skipped" in html
    assert "sync-heat-unknown" in html
    assert html.count("sync-heat-cell") == 4

