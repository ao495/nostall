from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.law_revision_engine import build_revision_candidates


def test_c8_5_fusion_engine_outputs_fused_adjustments(tmp_path: Path) -> None:
    stats_path = tmp_path / "zero_api_daily_stats.json"
    state_path = tmp_path / "map_kernel_state.json"
    role_path = tmp_path / "kernel_role_weight_adjustments.json"
    out_path = tmp_path / "kernel_revision_candidates.json"

    stats_path.write_text(
        json.dumps(
            {
                "date": "2026-02-18",
                "total": 20,
                "match": 10,
                "match_rate": 0.5,
                "divergence_patterns": {"stabilize→converge": 4},
                "zero_api_summary": {"avg_confidence": 0.75},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    state_path.write_text(json.dumps({"rules": []}, ensure_ascii=False), encoding="utf-8")
    role_path.write_text(
        json.dumps({"law_adjustments": {"consistency_law": 0.10}}, ensure_ascii=False),
        encoding="utf-8",
    )

    payload = build_revision_candidates(
        zero_api_stats_path=stats_path,
        state_path=state_path,
        role_weight_adjustments_path=role_path,
        output_path=out_path,
    )
    assert "role_adjustments" in payload
    assert "fused_adjustments" in payload
    assert "fusion_metadata" in payload
    assert payload["fusion_metadata"]["alpha"] == 0.5
    assert abs(payload["fused_adjustments"]["consistency_law"]) <= 0.20

