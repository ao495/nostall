from __future__ import annotations

from no_stall_ai.no_stall.reasoning.recovery_manager import recover_reasoning


def test_law_bias_merge_sums_bias_values() -> None:
    def llm_callback(_p: str) -> str:
        return "ok"

    def sensor_evaluator(_output: str, _prev: dict, _loop: int, _ctx: dict) -> dict:
        return {"consistency": 0.95}

    out = recover_reasoning(
        prompt="bias merge",
        sensor_scores={"consistency": 0.1},
        thresholds={"consistency": 0.8},
        llm_callback=llm_callback,
        max_loops=1,
        context={"sensor_evaluator": sensor_evaluator, "dominant_laws": ["law_consistency", "law_consistency"]},
    )

    bias = out["drift_trace"][-1]["law_correction"]["bias"]
    assert "consistency" in bias
    assert abs(float(bias["consistency"]) - 0.60) < 1e-9

