from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.build_mini_role_impact_dashboard import build_mini_role_impact_dashboard


def test_b4_dashboard_renders_adjustment_section(tmp_path: Path) -> None:
    data_path = tmp_path / "mini_role_impact_data.json"
    adj_path = tmp_path / "kernel_role_weight_adjustments.json"
    out_html = tmp_path / "mini_role_impact_dashboard.html"

    data_path.write_text(
        json.dumps(
            {
                "role_kernel_mode_heatmap": {"explorer": {"exploration": 1}},
                "role_law_weight_heatmap": {"explorer": {"mode_selection_law": 0.1}},
                "role_summary": {"explorer": {"count": 1, "avg_drift": 0.3, "match_rate": 0.5}},
                "top_contributors": [],
                "total_records": 1,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    adj_path.write_text(
        json.dumps(
            {
                "role_ratios": {"explorer": 0.33, "stabilizer": 0.33, "evaluator": 0.34},
                "law_adjustments": {"consistency_law": 0.01},
                "preview_law_weights": {"consistency_law": 1.01},
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    p = build_mini_role_impact_dashboard(
        data_json=data_path,
        adjustments_json=adj_path,
        output_html=out_html,
    )
    html = p.read_text(encoding="utf-8")
    assert "B4 Role-Weighted Law Adjustments (Preview)" in html
    assert "consistency_law" in html
    assert "preview_weight" in html

