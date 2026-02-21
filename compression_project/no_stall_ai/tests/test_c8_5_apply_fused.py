from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.law_revision_applier import apply_kernel_revision


def _write(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_c8_5_apply_uses_fused_adjustments(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    candidates_path = tmp_path / "candidates.json"
    decision_path = tmp_path / "decision.json"
    apply_path = tmp_path / "apply_result.json"

    _write(state_path, {"laws": {"consistency_law": {"weight": 1.0}}, "rules": []})
    _write(
        candidates_path,
        {
            "law_adjustments": {"consistency_law": -0.10},
            "fused_adjustments": {"consistency_law": 0.05},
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
    # fused(+0.05) should win over law_adjustments(-0.10)
    assert abs(updated["laws"]["consistency_law"]["weight"] - 1.05) < 1e-9

