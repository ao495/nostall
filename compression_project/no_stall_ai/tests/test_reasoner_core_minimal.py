from no_stall.minis.reasoner_core.core import MiniReasonerCore


def test_reasoner_core_default_structure_first() -> None:
    core = MiniReasonerCore()
    result = core.run(
        {
            "task": "ユーザー要求を整理して実装計画を作成する",
            "constraints": {"required": ["再現性", "簡潔さ"], "priority": ["安全性"]},
            "context": {"subject": "NoStall"},
            "meta": {"max_attempts": 3, "policy_mode": "auto"},
        }
    )

    output = result["result"]
    scores = result["scores"]
    meta = result["meta"]

    assert isinstance(output["conclusion"], str)
    assert isinstance(output["structured"], dict)
    assert meta["policy_mode_selected"] == "structure-first"
    assert 0.0 <= scores["coherence"] <= 1.0
    assert 0.0 <= scores["drift"] <= 1.0
    assert 0.0 <= scores["stability"] <= 1.0
    assert 0.0 <= scores["reward_gain"] <= 1.0


def test_reasoner_core_explicit_policy_mode() -> None:
    core = MiniReasonerCore()
    result = core.run(
        {
            "task": "制約優先で候補を選定する",
            "constraints": {"required": ["監査可能性"], "forbidden": ["推測"]},
            "context": {"previous_structured": {"reasoning_table": {"policy": "constraint-first"}}},
            "meta": {"max_attempts": 2, "policy_mode": "constraint-first"},
        }
    )

    assert result["meta"]["policy_mode_selected"] == "constraint-first"
    steps = [entry["step"] for entry in result["trace"]]
    assert "structure_parse" in steps
    assert "constraint_filter" in steps
    assert "reasoning_policy_select" in steps
    assert "inference_run" in steps
    assert "drift_check" in steps
    assert "assemble_conclusion" in steps

