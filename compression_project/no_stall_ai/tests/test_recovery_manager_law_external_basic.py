from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.reasoning.recovery_manager import recover_reasoning


def test_external_yaml_overrides_prompt_and_source(tmp_path: Path) -> None:
    yaml_path = tmp_path / "law_templates.yaml"
    yaml_path.write_text(
        "\n".join(
            [
                "law_consistency:",
                "  prompt: \"[EXT] consistency prompt\"",
                "  bias:",
                "    consistency: 0.31",
            ]
        ),
        encoding="utf-8",
    )
    prompts: list[str] = []

    def llm_callback(p: str) -> str:
        prompts.append(p)
        return "ok"

    def sensor_evaluator(_output: str, _prev: dict, _loop: int, _ctx: dict) -> dict:
        return {"consistency": 0.9}

    out = recover_reasoning(
        prompt="external basic",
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

    assert "[EXT] consistency prompt" in prompts[-1]
    lc = out["drift_trace"][-1]["law_correction"]
    assert lc["law_template_source"] == "external"
    assert abs(float(lc["bias_after_priority"]["consistency"]) - 0.31) < 1e-9

