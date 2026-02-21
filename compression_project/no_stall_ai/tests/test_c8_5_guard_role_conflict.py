from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.law_revision_guard import build_revision_decision


def _write(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_c8_5_guard_holds_on_sign_conflict(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    stats_path = tmp_path / "stats.json"
    cand_path = tmp_path / "cand.json"
    out_path = tmp_path / "decision.json"

    _write(state_path, {"laws": {"consistency_law": {"weight": 1.0}}, "constraints": {"forbidden_modes": []}})
    _write(
        stats_path,
        {
            "match_rate": 0.80,
            "divergence_patterns": {"stabilize→converge": 6},
            "zero_api_summary": {"avg_confidence": 0.80},
        },
    )
    _write(
        cand_path,
        {
            "law_adjustments": {"consistency_law": 0.05},
            "role_adjustments": {"consistency_law": -0.08},
            "fused_adjustments": {"consistency_law": 0.01},
        },
    )

    payload = build_revision_decision(
        kernel_state_path=state_path,
        stats_path=stats_path,
        candidates_path=cand_path,
        output_path=out_path,
    )
    assert payload["decision"] == "hold"
    assert payload["stage"] == "fusion_guard"


def test_c8_5_guard_holds_when_strong_role_and_low_confidence(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    stats_path = tmp_path / "stats.json"
    cand_path = tmp_path / "cand.json"
    out_path = tmp_path / "decision.json"

    _write(state_path, {"laws": {"consistency_law": {"weight": 1.0}}, "constraints": {"forbidden_modes": []}})
    _write(
        stats_path,
        {
            "match_rate": 0.80,
            "divergence_patterns": {"stabilize→converge": 6},
            "zero_api_summary": {"avg_confidence": 0.58},
        },
    )
    _write(
        cand_path,
        {
            "law_adjustments": {"consistency_law": 0.05},
            "role_adjustments": {"consistency_law": 0.16},
            "fused_adjustments": {"consistency_law": 0.13},
        },
    )

    payload = build_revision_decision(
        kernel_state_path=state_path,
        stats_path=stats_path,
        candidates_path=cand_path,
        output_path=out_path,
    )
    assert payload["decision"] == "hold"
    assert payload["stage"] == "fusion_guard"

