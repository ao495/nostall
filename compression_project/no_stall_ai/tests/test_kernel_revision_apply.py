from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.law_revision_applier import apply_kernel_revision


def _write(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_apply_kernel_revision_approve_updates_state(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    candidates_path = tmp_path / "candidates.json"
    decision_path = tmp_path / "decision.json"
    apply_path = tmp_path / "apply_result.json"

    _write(
        state_path,
        {
            "laws": {
                "drift_correction_law": {"weight": 1.0},
                "consistency_law": {"weight": 1.0},
            },
            "rules": [{"id": "r_stabilize", "then": {"next_mode": "stabilize"}, "weight": 1.0}],
        },
    )
    _write(
        candidates_path,
        {
            "law_adjustments": {"drift_correction_law": 0.04},
            "rule_adjustments": [{"rule_id": "r_stabilize", "suggested_change": "increase_weight", "confidence": 0.7}],
        },
    )
    _write(decision_path, {"decision": "approve"})

    result = apply_kernel_revision(
        kernel_state_path=state_path,
        candidates_path=candidates_path,
        decision_path=decision_path,
        output_state_path=state_path,
        apply_result_path=apply_path,
    )
    assert result["applied"] is True
    updated = json.loads(state_path.read_text(encoding="utf-8"))
    assert updated["laws"]["drift_correction_law"]["weight"] > 1.0
    assert updated["rules"][0]["weight"] > 1.0
    assert apply_path.exists()


def test_apply_kernel_revision_non_approve_keeps_state(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    candidates_path = tmp_path / "candidates.json"
    decision_path = tmp_path / "decision.json"
    apply_path = tmp_path / "apply_result.json"

    original = {
        "laws": {"drift_correction_law": {"weight": 1.0}},
        "rules": [{"id": "r_stabilize", "weight": 1.0}],
    }
    _write(state_path, original)
    _write(candidates_path, {"law_adjustments": {"drift_correction_law": 0.08}})
    _write(decision_path, {"decision": "hold"})

    result = apply_kernel_revision(
        kernel_state_path=state_path,
        candidates_path=candidates_path,
        decision_path=decision_path,
        output_state_path=state_path,
        apply_result_path=apply_path,
    )
    assert result["applied"] is False
    after = json.loads(state_path.read_text(encoding="utf-8"))
    assert after == original

