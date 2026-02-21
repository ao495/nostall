from __future__ import annotations

from no_stall_ai.no_stall.reasoning.recovery_manager import recover_reasoning


def test_law_guidance_single_law_is_embedded_in_prompt() -> None:
    prompts: list[str] = []

    def llm_callback(p: str) -> str:
        prompts.append(p)
        return "ok"

    def sensor_evaluator(_output: str, _prev: dict, _loop: int, _ctx: dict) -> dict:
        return {"consistency": 0.9}

    out = recover_reasoning(
        prompt="修復して",
        sensor_scores={"consistency": 0.2},
        thresholds={"consistency": 0.8},
        llm_callback=llm_callback,
        max_loops=1,
        context={"sensor_evaluator": sensor_evaluator, "dominant_laws": ["law_consistency"]},
    )

    assert out["stabilized"] is True
    repair_prompt = prompts[-1]
    assert "[LAW-GUIDED CORRECTION]" in repair_prompt
    assert "一貫性を優先" in repair_prompt
    assert out["drift_trace"][-1]["law_correction"]["applied_laws"] == ["law_consistency"]

