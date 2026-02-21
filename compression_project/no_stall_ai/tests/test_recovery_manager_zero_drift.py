from __future__ import annotations

from no_stall_ai.no_stall.reasoning.recovery_manager import recover_reasoning


def test_recover_reasoning_unbounded_mode_converges() -> None:
    state = {"loop": 0}

    def llm_callback(_p: str) -> str:
        return "retry"

    def sensor_evaluator(_output: str, _prev: dict, loop: int, _ctx: dict) -> dict:
        state["loop"] = loop
        if loop < 4:
            return {"consistency": 0.6 + loop * 0.05}
        return {"consistency": 0.9}

    out = recover_reasoning(
        prompt="揺らぎゼロ収束",
        sensor_scores={"consistency": 0.4},
        thresholds={"consistency": 0.85},
        llm_callback=llm_callback,
        max_loops=-1,
        context={"sensor_evaluator": sensor_evaluator, "max_unbounded_loops": 8},
    )

    assert out["stabilized"] is True
    assert out["loop_count"] == 4
    assert state["loop"] == 4
    assert len(out["drift_trace"]) == 5

