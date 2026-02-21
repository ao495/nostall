from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.map_kernel import run_kernel_cycle


def test_map_kernel_constraints_trigger_runtime_guard(tmp_path: Path) -> None:
    out = run_kernel_cycle(
        {
            "mini_id": "m-guard",
            "cycle_id": "c-guard",
            "input_summary": "x",
            "result": "y",
            "score": 0.2,
            "drift": 0.1,
            "runtime_ms": 45000,
            "mode_used": "draft",
            "law_hits": {},
            "success": False,
        },
        state_path=tmp_path / "state.json",
        log_path=tmp_path / "log.jsonl",
        recommendation_path=tmp_path / "rec.json",
    )
    assert out["next_mode"] == "early_stop"
    assert out["stabilizer"]["enabled"] is True
    assert out["rule"] == "runtime_guard"

