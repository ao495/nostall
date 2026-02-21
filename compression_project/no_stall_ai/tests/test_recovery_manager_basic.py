from __future__ import annotations

from no_stall_ai.no_stall.reasoning.recovery_manager import recover_reasoning


def test_recover_reasoning_stabilizes_within_three_loops() -> None:
    calls = {"n": 0}
    seq = [
        {"consistency": 0.70, "logic": 0.72},
        {"consistency": 0.80, "logic": 0.78},
        {"consistency": 0.91, "logic": 0.92},
    ]

    def llm_callback(p: str) -> str:
        calls["n"] += 1
        return f"out-{calls['n']}::{p[:24]}"

    def sensor_evaluator(_output: str, _prev: dict, loop: int, _ctx: dict) -> dict:
        idx = min(loop - 1, len(seq) - 1)
        return seq[idx]

    out = recover_reasoning(
        prompt="整合した回答を作成",
        sensor_scores={"consistency": 0.65, "logic": 0.60},
        thresholds={"consistency": 0.85, "logic": 0.85},
        llm_callback=llm_callback,
        max_loops=3,
        context={"sensor_evaluator": sensor_evaluator},
    )

    assert out["stabilized"] is True
    assert out["loop_count"] == 3
    assert len(out["drift_trace"]) == 4  # loop0 + loop1..3

