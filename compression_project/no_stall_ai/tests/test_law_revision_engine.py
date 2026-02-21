from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.law_revision_engine import build_revision_candidates


def test_law_revision_engine_builds_candidates(tmp_path: Path) -> None:
    stats_path = tmp_path / "zero_api_daily_stats.json"
    state_path = tmp_path / "map_kernel_state.json"
    out_path = tmp_path / "kernel_revision_candidates.json"

    stats_path.write_text(
        json.dumps(
            {
                "date": "2026-02-18",
                "total": 20,
                "match": 12,
                "match_rate": 0.6,
                "divergence_patterns": {
                    "stabilize→converge": 4,
                    "grow→converge": 3,
                    "exploration→stabilize": 2,
                },
                "zero_api_summary": {"avg_confidence": 0.72, "high_confidence_cases": 8},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    state_path.write_text(
        json.dumps(
            {
                "rules": [
                    {"id": "r_stabilize", "then": {"next_mode": "stabilize"}},
                    {"id": "r_converge", "then": {"next_mode": "converge"}},
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    payload = build_revision_candidates(
        zero_api_stats_path=stats_path,
        state_path=state_path,
        output_path=out_path,
    )

    assert out_path.exists()
    assert payload["date"] == "2026-02-18"
    assert "law_adjustments" in payload
    assert "rule_adjustments" in payload
    assert "divergence_signals" in payload
    assert "drift_correction_law" in payload["law_adjustments"]

