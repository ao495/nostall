from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.mini_role_impact_engine import build_mini_role_impact_data


def test_mini_role_impact_engine_builds_heatmaps(tmp_path: Path) -> None:
    log_path = tmp_path / "map_kernel_log.jsonl"
    out_path = tmp_path / "mini_role_impact_data.json"

    rows = [
        {
            "input": {"mini_role": "explorer", "drift": 0.3},
            "output": {
                "next_mode": "exploration",
                "law_bias": {"drift_correction_law": 1.0},
                "zero_api_comparison": {"match": False, "kernel_next_mode": "exploration", "zero_api_next_mode": "stabilize"},
            },
        },
        {
            "input": {"mini_role": "stabilizer", "drift": 0.1},
            "output": {
                "next_mode": "stabilize",
                "law_bias": {"consistency_law": 0.8},
                "zero_api_comparison": {"match": True, "kernel_next_mode": "stabilize", "zero_api_next_mode": "stabilize"},
            },
        },
    ]
    log_path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")

    p = build_mini_role_impact_data(log_path=log_path, output_json=out_path)
    assert p.exists()
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["role_kernel_mode_heatmap"]["explorer"]["exploration"] == 1
    assert data["role_kernel_mode_heatmap"]["stabilizer"]["stabilize"] == 1
    assert "top_contributors" in data

