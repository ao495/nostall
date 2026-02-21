from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.build_kernel_longitudinal_dashboard import (
    build_kernel_longitudinal_dashboard,
)


def test_c9_kernel_longitudinal_dashboard_render(tmp_path: Path) -> None:
    stats = tmp_path / "kernel_longitudinal_stats.json"
    out = tmp_path / "kernel_longitudinal_dashboard.html"
    stats.write_text(
        json.dumps(
            {
                "history_count": 3,
                "window_days": 7,
                "dates": ["2026-02-16", "2026-02-17", "2026-02-18"],
                "law_weights": {
                    "drift_correction_law": [1.0, 1.1, 1.2],
                    "consistency_law": [1.0, 0.9, 0.95],
                    "mode_selection_law": [1.0, 1.0, 1.05],
                },
                "zero_api_match_rate": [0.70, 0.72, 0.75],
                "drift": {"median": [0.30, 0.25, 0.20], "variance": [0.01, 0.008, 0.006]},
                "role_ratios": {
                    "explorer": [0.33, 0.34, 0.35],
                    "stabilizer": [0.34, 0.33, 0.32],
                    "evaluator": [0.33, 0.33, 0.33],
                },
                "revision": {"applied": [0, 1, 0], "approved": [0, 1, 0], "rejected": [1, 0, 1], "held": [0, 0, 0]},
                "attractor_sequence": ["exploration", "growth", "stability"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    p = build_kernel_longitudinal_dashboard(stats_json=stats, output_html=out)
    assert p.exists()
    html = p.read_text(encoding="utf-8")
    assert "Kernel Evolution (C9)" in html
    assert "Law Weight Timeline" in html
    assert "Zero-API Match Timeline" in html
    assert "Drift Median / Variance" in html
    assert 'id="kernel_longitudinal_dashboard_panel"' not in html
    assert 'id="law_chart"' in html
    assert "Attractor Sequence" in html

