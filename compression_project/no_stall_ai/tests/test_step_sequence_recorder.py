from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.codegen.step_sequence_recorder import (
    record_step_sequence_event,
    sequence_prior_for_strategy,
)


def _event(idx: int, success: bool, strategy: str = "schema_clamp") -> dict:
    return {
        "node": f"n{idx}",
        "failure_type": "schema_mismatch" if idx % 2 else "none",
        "router_dominant_cause": "sigma_drop",
        "patch_strategy": strategy,
        "success": success,
        "metrics": {"drift_after": 0.01},
    }


def test_sequence_log_is_persisted(tmp_path: Path) -> None:
    state = tmp_path / "seq_state.json"
    out_dir = tmp_path / "logs"
    for i in range(3):
        record_step_sequence_event(_event(i, success=(i == 2)), state_path=state, out_dir=out_dir)
    files = list(out_dir.glob("step_sequence_patterns_*.jsonl"))
    assert files
    row = json.loads(files[0].read_text(encoding="utf-8").strip().splitlines()[-1])
    assert "sequence" in row
    assert "sequence_key" in row
    assert row["patch_strategy"] == "schema_clamp"


def test_sequence_prior_uses_min_trials_gate(tmp_path: Path) -> None:
    state = tmp_path / "seq_state.json"
    out_dir = tmp_path / "logs"
    for _ in range(5):
        record_step_sequence_event(_event(1, success=True), state_path=state, out_dir=out_dir)
    assert sequence_prior_for_strategy("schema_clamp", state_path=state, min_trials=20) == 0.0

