from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.analysis.structure_weight_analysis import (
    collect_step_learning_records,
    summarize_step_learning_by_mode,
)


def test_step_learning_summary_by_mode(tmp_path: Path) -> None:
    rows = [
        {
            "strategy_mode": "research_opt",
            "failure_type": "none",
            "output_schema_ok": True,
            "safe_fallback_used": False,
            "success": True,
            "metrics": {"sigma_after": 0.9},
        },
        {
            "strategy_mode": "research_opt",
            "failure_type": "constraint_violation",
            "output_schema_ok": False,
            "safe_fallback_used": True,
            "success": False,
            "metrics": {"sigma_after": 0.6},
        },
    ]
    path = tmp_path / "step_logic_metrics_20260214.jsonl"
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")

    records = collect_step_learning_records([path])
    summary = summarize_step_learning_by_mode(records)
    assert "research_opt" in summary
    row = summary["research_opt"]
    assert row["samples"] == 2
    assert row["step_logic_success_rate"] is not None
    assert row["step_safe_fallback_usage_rate"] is not None

