from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.map_kernel import run_kernel_cycle


def test_map_kernel_rule_selects_stabilize_on_high_drift(tmp_path: Path) -> None:
    out = run_kernel_cycle(
        {
            "mini_id": "m-rule",
            "cycle_id": "c-rule",
            "input_summary": "x",
            "result": "y",
            "score": 0.4,
            "drift": 0.7,
            "runtime_ms": 900,
            "mode_used": "improve",
            "law_hits": {},
            "success": False,
        },
        state_path=tmp_path / "state.json",
        log_path=tmp_path / "log.jsonl",
        recommendation_path=tmp_path / "rec.json",
    )
    assert out["next_mode"] in {"stabilize", "early_stop"}
    assert out["rule"] in {"r_drift_stabilize", "runtime_guard", "default_rule"}

