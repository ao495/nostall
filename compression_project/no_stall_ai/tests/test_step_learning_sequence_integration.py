from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.step_learning_recorder import record_step_learning_event


def test_step_learning_event_writes_sequence_logs(tmp_path: Path) -> None:
    for i in range(3):
        record_step_learning_event(
            node=f"n{i}",
            mini_id="m1",
            strategy_mode="structure_opt",
            structure_route=["a", "b"],
            input_schema_ok=True,
            output_schema_ok=bool(i == 2),
            constraint_violations=[],
            success=bool(i == 2),
            raw_output={"ok": i == 2},
            safe_fallback_used=bool(i != 2),
            out_dir=tmp_path,
            router_dominant_cause="sigma_drop",
            patch_strategy="schema_clamp",
            patch_applied=True,
            sequence_state_path=tmp_path / "seq_state.json",
            patch_xp_path=tmp_path / "xp.json",
        )
    seq_files = list(tmp_path.glob("step_sequence_patterns_*.jsonl"))
    assert seq_files

