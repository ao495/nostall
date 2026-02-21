from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.role_weight_revision_engine import build_role_weight_adjustments


def test_b4_role_weight_revision_builds_adjustments(tmp_path: Path) -> None:
    impact_path = tmp_path / "mini_role_impact_data.json"
    state_path = tmp_path / "map_kernel_state.json"
    out_path = tmp_path / "kernel_role_weight_adjustments.json"

    impact_path.write_text(
        json.dumps(
            {
                "role_summary": {
                    "explorer": {"count": 8, "avg_drift": 0.35, "match_rate": 0.55},
                    "stabilizer": {"count": 8, "avg_drift": 0.15, "match_rate": 0.70},
                    "evaluator": {"count": 8, "avg_drift": 0.22, "match_rate": 0.80},
                }
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    state_path.write_text(
        json.dumps(
            {
                "laws": {
                    "drift_correction_law": {"weight": 1.0},
                    "consistency_law": {"weight": 1.0},
                    "mode_selection_law": {"weight": 1.0},
                }
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    payload = build_role_weight_adjustments(
        role_impact_path=impact_path,
        state_path=state_path,
        output_path=out_path,
    )
    assert out_path.exists()
    assert "law_adjustments" in payload
    assert payload["law_adjustments"]["drift_correction_law"] >= 0.0
    assert payload["law_adjustments"]["consistency_law"] >= 0.0
    assert "preview_law_weights" in payload

