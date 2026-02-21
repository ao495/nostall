from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.law_revision_engine import build_revision_candidates


def test_b2_law_revision_includes_explorer_signal(tmp_path: Path) -> None:
    stats_path = tmp_path / "zero_api_daily_stats.json"
    state_path = tmp_path / "map_kernel_state.json"
    out_path = tmp_path / "kernel_revision_candidates.json"

    stats_path.write_text(
        json.dumps(
            {
                "date": "2026-02-18",
                "total": 20,
                "match": 10,
                "match_rate": 0.5,
                "divergence_patterns": {"exploration→stabilize": 6, "grow→converge": 3},
                "divergence_heatmap": {
                    "exploration": {"stabilize": 6, "converge": 2},
                },
                "zero_api_summary": {"avg_confidence": 0.72},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    state_path.write_text(json.dumps({"rules": []}, ensure_ascii=False), encoding="utf-8")

    payload = build_revision_candidates(
        zero_api_stats_path=stats_path,
        state_path=state_path,
        output_path=out_path,
    )

    assert payload["exploration_signal"] >= 0.0
    assert payload["novelty_bonus"] >= 0.0
    assert payload["novelty_bonus"] <= 0.10
    assert "role_mapping" in payload["context"]

