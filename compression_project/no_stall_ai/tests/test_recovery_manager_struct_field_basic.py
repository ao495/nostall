from __future__ import annotations

from no_stall_ai.no_stall.reasoning.recovery_manager import recover_reasoning


def test_structural_field_is_injected_into_repair_prompt() -> None:
    prompts: list[str] = []

    def llm_callback(p: str) -> str:
        prompts.append(p)
        return "repaired"

    def sensor_evaluator(_output: str, _prev: dict, _loop: int, _ctx: dict) -> dict:
        return {"consistency": 0.9}

    out = recover_reasoning(
        prompt="元の回答を改善",
        sensor_scores={"consistency": 0.5},
        thresholds={"consistency": 0.8},
        llm_callback=llm_callback,
        max_loops=1,
        context={
            "sensor_evaluator": sensor_evaluator,
            "structural_field": {
                "active_nodes": ["nA", "nB"],
                "dominant_laws": ["law_consistency"],
                "trajectory": ["start", "mid"],
            },
        },
    )

    assert out["loop_count"] == 1
    assert out["stabilized"] is True
    assert len(prompts) >= 2  # initial + repair
    repair_prompt = prompts[-1]
    assert "[構造フィールド指針]" in repair_prompt
    assert "active_nodes" in repair_prompt
    assert "dominant_laws" in repair_prompt

