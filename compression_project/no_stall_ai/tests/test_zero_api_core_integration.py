from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel import run_kernel_cycle


def test_zero_api_core_is_appended_to_recommendation(tmp_path: Path) -> None:
    out = run_kernel_cycle(
        {
            "mini_id": "m-zero-1",
            "cycle_id": "c-zero-1",
            "input_summary": "test",
            "result": "ok",
            "score": 0.7,
            "drift": 0.2,
            "runtime_ms": 1000,
            "mode_used": "draft",
            "law_hits": {},
            "success": True,
            "goal_distance": 0.3,
            "success_trend": 0.1,
        },
        state_path=tmp_path / "state.json",
        log_path=tmp_path / "log.jsonl",
        recommendation_path=tmp_path / "rec.json",
    )
    assert "zero_api_core" in out
    assert "zero_api_comparison" in out
    assert "next_mode" in out["zero_api_core"]
    assert "confidence" in out["zero_api_core"]
    assert "match" in out["zero_api_comparison"]


def test_zero_api_match_stats_are_stored(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    run_kernel_cycle(
        {
            "mini_id": "m-zero-2",
            "cycle_id": "c-zero-2",
            "score": 0.8,
            "drift": 0.1,
            "runtime_ms": 900,
            "mode_used": "draft",
            "law_hits": {},
            "success": True,
            "goal_distance": 0.1,
            "success_trend": 0.2,
        },
        state_path=state_path,
        log_path=tmp_path / "log.jsonl",
        recommendation_path=tmp_path / "rec.json",
    )
    st = json.loads(state_path.read_text(encoding="utf-8"))
    stats = st["xp_field"]["zero_api_stats"]
    assert stats["total"] >= 1
    assert 0.0 <= stats["match_rate"] <= 1.0

