from __future__ import annotations

from no_stall_ai.no_stall.reasoning.recovery_manager import recover_reasoning


def test_law_priority_scales_bias_merge() -> None:
    def llm_callback(_p: str) -> str:
        return "ok"

    def sensor_evaluator(_output: str, _prev: dict, _loop: int, _ctx: dict) -> dict:
        return {"consistency": 0.95}

    out = recover_reasoning(
        prompt="priority bias",
        sensor_scores={"consistency": 0.1},
        thresholds={"consistency": 0.8},
        llm_callback=llm_callback,
        max_loops=1,
        context={
            "sensor_evaluator": sensor_evaluator,
            "dominant_laws": ["law_consistency", "law_goal_alignment"],
            "law_priority": {"law_consistency": 0.5, "law_goal_alignment": 0.25},
        },
    )

    lc = out["drift_trace"][-1]["law_correction"]
    bias = lc["bias_after_priority"]
    # 0.30 * 0.5 = 0.15
    assert abs(float(bias["consistency"]) - 0.15) < 1e-9
    # -0.20 * 0.25 = -0.05
    assert abs(float(bias["goal_dist"]) + 0.05) < 1e-9

