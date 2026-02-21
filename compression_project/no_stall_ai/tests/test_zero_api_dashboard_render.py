from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.build_zero_api_dashboard import build_zero_api_dashboard


def test_zero_api_dashboard_render_contains_core_sections(tmp_path: Path) -> None:
    stats_path = tmp_path / "zero_api_daily_stats.json"
    stats_path.write_text(
        json.dumps(
            {
                "date": "2026-02-18",
                "total": 10,
                "match": 8,
                "match_rate": 0.8,
                "divergence_patterns": {"stabilize→exploration": 2},
                "top_pattern": "stabilize→exploration",
                "kernel_law_weights": {
                    "drift_correction": 1.11,
                    "consistency": 1.22,
                    "mode_selection": 1.05,
                },
                "zero_api_summary": {"avg_confidence": 0.67, "high_confidence_cases": 4},
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    out_html = tmp_path / "zero_api_dashboard.html"
    p = build_zero_api_dashboard(stats_json=stats_path, output_html=out_html)
    assert p.exists()
    html = p.read_text(encoding="utf-8")
    assert "Kernel Zero-API Dashboard" in html
    assert "Divergence Patterns" in html
    assert "match_rate" in html
    assert "stabilize→exploration" in html

