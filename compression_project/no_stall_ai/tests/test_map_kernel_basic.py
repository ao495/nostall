from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel import get_latest_recommendation, run_kernel_cycle


def test_map_kernel_cycle_creates_state_log_and_recommendation(tmp_path: Path) -> None:
    state_path = tmp_path / "map_kernel_state.json"
    log_path = tmp_path / "map_kernel_log.jsonl"
    rec_path = tmp_path / "map_kernel_recommendation.json"

    out = run_kernel_cycle(
        {
            "mini_id": "m1",
            "cycle_id": "c1",
            "input_summary": "hello",
            "result": "ok",
            "score": 0.8,
            "drift": 0.1,
            "runtime_ms": 1200,
            "mode_used": "draft",
            "law_hits": {"mode_selection_law": True},
            "success": True,
        },
        state_path=state_path,
        log_path=log_path,
        recommendation_path=rec_path,
    )
    assert "next_mode" in out
    assert state_path.exists()
    assert log_path.exists()
    assert rec_path.exists()

    rec = get_latest_recommendation(rec_path)
    assert isinstance(rec, dict)
    assert "constraints" in rec

    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert state["xp_field"]["cycle_stats"]["total_cycles"] == 1

