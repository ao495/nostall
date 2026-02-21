from __future__ import annotations

from no_stall_ai.no_stall.reasoning.recovery_manager import recover_reasoning


def test_law_priority_controls_prompt_order() -> None:
    prompts: list[str] = []

    def llm_callback(p: str) -> str:
        prompts.append(p)
        return "ok"

    def sensor_evaluator(_output: str, _prev: dict, _loop: int, _ctx: dict) -> dict:
        return {"consistency": 0.95}

    out = recover_reasoning(
        prompt="priority order",
        sensor_scores={"consistency": 0.2},
        thresholds={"consistency": 0.8},
        llm_callback=llm_callback,
        max_loops=1,
        context={
            "sensor_evaluator": sensor_evaluator,
            "dominant_laws": ["law_goal_alignment", "law_consistency"],
            "law_priority": {"law_goal_alignment": 0.2, "law_consistency": 0.8},
        },
    )

    repair_prompt = prompts[-1]
    i_consistency = repair_prompt.find("一貫性を優先")
    i_goal = repair_prompt.find("長期ゴール")
    assert i_consistency != -1 and i_goal != -1
    assert i_consistency < i_goal
    assert out["drift_trace"][-1]["law_correction"]["applied_laws_priority_order"] == [
        "law_consistency",
        "law_goal_alignment",
    ]
