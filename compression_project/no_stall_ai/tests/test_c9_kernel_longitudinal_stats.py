from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.build_kernel_longitudinal_stats import build_kernel_longitudinal_stats


def test_c9_kernel_longitudinal_stats_build(tmp_path: Path) -> None:
    kernel_state = tmp_path / "map_kernel_state.json"
    zero_api_daily = tmp_path / "zero_api_daily_stats.json"
    reasoner_daily = tmp_path / "reasoner_daily_report.json"
    role_impact = tmp_path / "mini_role_impact_data.json"
    decision = tmp_path / "kernel_revision_decision.json"
    apply_result = tmp_path / "kernel_revision_apply_result.json"
    attractor = tmp_path / "attractor_dashboard_data.json"
    history = tmp_path / "kernel_longitudinal_history.jsonl"
    out = tmp_path / "kernel_longitudinal_stats.json"

    kernel_state.write_text(
        json.dumps(
            {
                "laws": {
                    "drift_correction_law": {"weight": 1.10},
                    "consistency_law": {"weight": 0.95},
                    "mode_selection_law": {"weight": 1.20},
                }
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    zero_api_daily.write_text(
        json.dumps({"match_rate": 0.75}, ensure_ascii=False),
        encoding="utf-8",
    )
    reasoner_daily.write_text(
        json.dumps({"drift_values": [0.1, 0.2, 0.3]}, ensure_ascii=False),
        encoding="utf-8",
    )
    role_impact.write_text(
        json.dumps(
            {
                "role_summary": {
                    "explorer": {"count": 3},
                    "stabilizer": {"count": 2},
                    "evaluator": {"count": 1},
                }
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    decision.write_text(json.dumps({"decision": "hold"}, ensure_ascii=False), encoding="utf-8")
    apply_result.write_text(json.dumps({"applied": False}, ensure_ascii=False), encoding="utf-8")
    attractor.write_text(json.dumps({"attractor": "stability"}, ensure_ascii=False), encoding="utf-8")

    p = build_kernel_longitudinal_stats(
        kernel_state_path=kernel_state,
        zero_api_daily_path=zero_api_daily,
        reasoner_daily_path=reasoner_daily,
        role_impact_path=role_impact,
        revision_decision_path=decision,
        revision_apply_path=apply_result,
        attractor_data_path=attractor,
        history_path=history,
        output_json=out,
        window_days=7,
    )
    assert p.exists()
    data = json.loads(p.read_text(encoding="utf-8"))

    assert data["window_days"] == 7
    assert "law_weights" in data
    assert "zero_api_match_rate" in data
    assert "drift" in data
    assert "role_ratios" in data
    assert "revision" in data
    assert "attractor_sequence" in data
    assert len(data["dates"]) == data["history_count"]

