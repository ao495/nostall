from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.build_zero_api_dashboard import build_zero_api_dashboard


def test_zero_api_heatmap_dashboard_contains_heatmap_table(tmp_path: Path) -> None:
    stats_path = tmp_path / "stats.json"
    stats_path.write_text(
        json.dumps(
            {
                "date": "2026-02-18",
                "total": 5,
                "match": 3,
                "match_rate": 0.6,
                "divergence_patterns": {"stabilize→exploration": 2},
                "divergence_heatmap": {
                    "stabilize": {"stabilize": 1, "exploration": 2},
                    "exploration": {"stabilize": 0, "exploration": 2},
                },
                "top_pattern": "stabilize→exploration",
                "kernel_law_weights": {
                    "drift_correction": 1.0,
                    "consistency": 1.1,
                    "mode_selection": 1.2,
                },
                "zero_api_summary": {"avg_confidence": 0.7, "high_confidence_cases": 2},
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    out_html = tmp_path / "dashboard.html"
    build_zero_api_dashboard(stats_json=stats_path, output_html=out_html)
    html = out_html.read_text(encoding="utf-8")
    assert "Divergence Heatmap" in html
    assert "kernel \\ zero" in html
    assert "stabilize" in html
    assert "exploration" in html

