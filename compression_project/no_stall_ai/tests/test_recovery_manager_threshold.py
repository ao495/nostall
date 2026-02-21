from __future__ import annotations

from no_stall_ai.no_stall.reasoning.recovery_manager import recover_reasoning


def test_recover_reasoning_stops_without_convergence() -> None:
    def llm_callback(_p: str) -> str:
        return "fixed-output"

    # evaluator returns always below threshold
    def sensor_evaluator(_output: str, _prev: dict, _loop: int, _ctx: dict) -> dict:
        return {"consistency": 0.79, "logic": 0.74}

    out = recover_reasoning(
        prompt="論理を改善",
        sensor_scores={"consistency": 0.50, "logic": 0.50},
        thresholds={"consistency": 0.80, "logic": 0.80},
        llm_callback=llm_callback,
        max_loops=2,
        context={"sensor_evaluator": sensor_evaluator},
    )

    assert out["stabilized"] is False
    assert out["loop_count"] == 2
    assert len(out["drift_trace"]) == 3
    assert out["drift_trace"][-1]["failed"] == ["consistency", "logic"]

