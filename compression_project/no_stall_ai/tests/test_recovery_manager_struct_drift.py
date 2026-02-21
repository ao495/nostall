from __future__ import annotations

from no_stall_ai.no_stall.reasoning.recovery_manager import recover_reasoning


def test_structural_drift_is_added_to_failed_sensors() -> None:
    def llm_callback(_p: str) -> str:
        return "out"

    # pass normal sensor thresholds, but structural drift remains high
    def sensor_evaluator(_output: str, _prev: dict, _loop: int, _ctx: dict) -> dict:
        return {"consistency": 0.95}

    def struct_field_evaluator(_output: str, _prev: dict, _loop: int, _ctx: dict) -> dict:
        return {
            "active_nodes": ["nX"],
            "dominant_laws": ["law_new"],
            "trajectory": ["x"],
        }

    out = recover_reasoning(
        prompt="構造維持で修復",
        sensor_scores={"consistency": 0.6},
        thresholds={"consistency": 0.8},
        llm_callback=llm_callback,
        max_loops=1,
        context={
            "sensor_evaluator": sensor_evaluator,
            "structural_field": {
                "active_nodes": ["nA", "nB"],
                "dominant_laws": ["law_old"],
                "trajectory": ["a", "b"],
            },
            "structural_field_evaluator": struct_field_evaluator,
            "struct_threshold": 0.05,
        },
    )

    assert out["stabilized"] is False
    assert out["loop_count"] == 1
    assert "structural_drift" in out["drift_trace"][-1]["failed"]
    assert out["drift_trace"][-1]["structural_drift"] > 0.05

