from __future__ import annotations

from no_stall_ai.no_stall.reasoning.recovery_manager import recover_reasoning


def test_law_priority_fallback_defaults_to_one() -> None:
    def llm_callback(_p: str) -> str:
        return "ok"

    def sensor_evaluator(_output: str, _prev: dict, _loop: int, _ctx: dict) -> dict:
        return {"consistency": 0.9}

    out = recover_reasoning(
        prompt="priority fallback",
        sensor_scores={"consistency": 0.1},
        thresholds={"consistency": 0.8},
        llm_callback=llm_callback,
        max_loops=1,
        context={
            "sensor_evaluator": sensor_evaluator,
            "dominant_laws": ["law_consistency", "law_goal_alignment"],
            # law_priority omitted
        },
    )

    lc = out["drift_trace"][-1]["law_correction"]
    assert lc["priority"]["law_consistency"] == 1.0
    assert lc["priority"]["law_goal_alignment"] == 1.0
    # unchanged from template defaults when priority=1.0
    assert abs(float(lc["bias_after_priority"]["consistency"]) - 0.30) < 1e-9
    assert abs(float(lc["bias_after_priority"]["goal_dist"]) + 0.20) < 1e-9

