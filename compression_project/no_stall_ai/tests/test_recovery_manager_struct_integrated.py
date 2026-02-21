from __future__ import annotations

from no_stall_ai.no_stall.reasoning.recovery_manager import recover_reasoning


def test_structural_snapshot_is_recorded_in_trace() -> None:
    def llm_callback(_p: str) -> str:
        return "ok"

    def sensor_evaluator(_output: str, _prev: dict, _loop: int, _ctx: dict) -> dict:
        return {"consistency": 0.92, "logic": 0.93}

    def struct_field_evaluator(_output: str, _prev: dict, _loop: int, _ctx: dict) -> dict:
        return {
            "active_nodes": ["n1", "n2"],
            "dominant_laws": ["law_consistency"],
            "trajectory": ["start", "end"],
        }

    out = recover_reasoning(
        prompt="統合テスト",
        sensor_scores={"consistency": 0.4, "logic": 0.5},
        thresholds={"consistency": 0.8, "logic": 0.8},
        llm_callback=llm_callback,
        max_loops=1,
        context={
            "sensor_evaluator": sensor_evaluator,
            "structural_field": {"active_nodes": ["seed"], "dominant_laws": [], "trajectory": []},
            "structural_field_evaluator": struct_field_evaluator,
            "struct_threshold": 1.0,  # do not fail on structural drift
        },
    )

    assert out["stabilized"] is True
    assert out["loop_count"] == 1
    assert "structural_snapshot" in out["drift_trace"][0]
    assert "structural_snapshot" in out["drift_trace"][-1]
    assert out["drift_trace"][-1]["structural_snapshot"]["active_nodes"] == ["n1", "n2"]
