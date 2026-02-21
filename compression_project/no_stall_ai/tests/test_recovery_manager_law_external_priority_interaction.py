from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.reasoning.recovery_manager import recover_reasoning


def test_external_templates_and_priority_interaction() -> None:
    yaml_path = Path("no_stall/laws/law_correction_templates.yaml")

    def llm_callback(_p: str) -> str:
        return "ok"

    def sensor_evaluator(_output: str, _prev: dict, _loop: int, _ctx: dict) -> dict:
        return {"consistency": 0.95}

    out = recover_reasoning(
        prompt="external priority",
        sensor_scores={"consistency": 0.1},
        thresholds={"consistency": 0.8},
        llm_callback=llm_callback,
        max_loops=1,
        context={
            "sensor_evaluator": sensor_evaluator,
            "dominant_laws": ["law_consistency", "law_goal_alignment"],
            "law_priority": {"law_consistency": 0.5, "law_goal_alignment": 0.25},
            "law_templates_path": str(yaml_path),
        },
    )

    lc = out["drift_trace"][-1]["law_correction"]
    assert lc["law_template_source"] == "external"
    assert lc["applied_laws_priority_order"] == ["law_consistency", "law_goal_alignment"]
    assert abs(float(lc["bias_after_priority"]["consistency"]) - 0.15) < 1e-9
    assert abs(float(lc["bias_after_priority"]["goal_dist"]) + 0.05) < 1e-9

