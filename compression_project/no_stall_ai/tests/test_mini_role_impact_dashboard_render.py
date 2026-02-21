from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.build_mini_role_impact_dashboard import build_mini_role_impact_dashboard


def test_mini_role_impact_dashboard_render(tmp_path: Path) -> None:
    data_path = tmp_path / "mini_role_impact_data.json"
    out_html = tmp_path / "mini_role_impact_dashboard.html"
    data_path.write_text(
        json.dumps(
            {
                "role_kernel_mode_heatmap": {
                    "explorer": {"exploration": 3},
                    "stabilizer": {"stabilize": 4},
                    "evaluator": {"continue": 2},
                },
                "role_law_weight_heatmap": {
                    "explorer": {"drift_correction_law": 1.2},
                    "stabilizer": {"consistency_law": 1.5},
                    "evaluator": {"mode_selection_law": 0.9},
                },
                "role_summary": {
                    "explorer": {"count": 3, "avg_drift": 0.2, "match_rate": 0.5},
                },
                "top_contributors": [{"role": "stabilizer", "law": "consistency_law", "score": 1.5}],
                "total_records": 9,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    p = build_mini_role_impact_dashboard(data_json=data_path, output_html=out_html)
    assert p.exists()
    html = p.read_text(encoding="utf-8")
    assert "Mini Role Impact Dashboard" in html
    assert "Role × Kernel Mode Heatmap" in html
    assert "Top Contributors" in html
    assert "stabilizer" in html

