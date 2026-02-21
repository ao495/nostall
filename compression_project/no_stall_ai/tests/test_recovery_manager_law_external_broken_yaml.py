from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.reasoning.recovery_manager import recover_reasoning


def test_external_yaml_broken_falls_back_to_internal(tmp_path: Path) -> None:
    yaml_path = tmp_path / "broken.yaml"
    yaml_path.write_text("law_consistency: [unclosed", encoding="utf-8")

    def llm_callback(_p: str) -> str:
        return "ok"

    def sensor_evaluator(_output: str, _prev: dict, _loop: int, _ctx: dict) -> dict:
        return {"consistency": 0.9}

    out = recover_reasoning(
        prompt="external broken",
        sensor_scores={"consistency": 0.1},
        thresholds={"consistency": 0.8},
        llm_callback=llm_callback,
        max_loops=1,
        context={
            "sensor_evaluator": sensor_evaluator,
            "dominant_laws": ["law_consistency"],
            "law_templates_path": str(yaml_path),
        },
    )

    lc = out["drift_trace"][-1]["law_correction"]
    assert lc["law_template_source"] == "internal"
    assert abs(float(lc["bias_after_priority"]["consistency"]) - 0.30) < 1e-9

