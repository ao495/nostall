from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.reasoning.recovery_manager import recover_reasoning


def test_external_yaml_partial_definition_uses_internal_bias_fallback(tmp_path: Path) -> None:
    yaml_path = tmp_path / "law_templates.yaml"
    yaml_path.write_text(
        "\n".join(
            [
                "law_goal_alignment:",
                "  prompt: \"[EXT] goal prompt only\"",
            ]
        ),
        encoding="utf-8",
    )

    def llm_callback(_p: str) -> str:
        return "ok"

    def sensor_evaluator(_output: str, _prev: dict, _loop: int, _ctx: dict) -> dict:
        return {"consistency": 0.9}

    out = recover_reasoning(
        prompt="external partial",
        sensor_scores={"consistency": 0.1},
        thresholds={"consistency": 0.8},
        llm_callback=llm_callback,
        max_loops=1,
        context={
            "sensor_evaluator": sensor_evaluator,
            "dominant_laws": ["law_goal_alignment"],
            "law_templates_path": str(yaml_path),
        },
    )

    lc = out["drift_trace"][-1]["law_correction"]
    # bias fallback to internal default
    assert abs(float(lc["bias_after_priority"]["goal_dist"]) + 0.20) < 1e-9
    assert lc["law_template_source"] == "external"

