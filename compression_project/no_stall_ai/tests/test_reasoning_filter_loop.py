from __future__ import annotations

from no_stall_ai.no_stall.reasoning.reasoning_filter_loop import ReasoningFilterLoop


def test_reasoning_filter_loop_fast_mode_stable() -> None:
    loop = ReasoningFilterLoop(mode="fast")
    context = {
        "prompt": "設計方針を出力せよ",
        "expected_role": "architect",
        "domain": "scheduler",
        "structural_field": {"drift": 0.1},
    }

    def llm_fn(_prompt: str) -> str:
        return "architect scheduler について整合的に説明します。"

    r = loop.run(context, llm_fn)
    assert r["stabilized"] is True
    assert isinstance(r["sensor_trace"], list)
    assert r["loops_used"] >= 1
    assert "architect" in str(r["output"])


def test_reasoning_filter_loop_recovers_from_instability() -> None:
    loop = ReasoningFilterLoop(mode="safe")
    context = {
        "prompt": "回答を改善せよ",
        "expected_role": "architect",
        "domain": "scheduler",
        "structural_field": {"drift": 0.0},
    }
    calls = {"n": 0}

    def llm_fn(prompt: str) -> str:
        calls["n"] += 1
        if "センサーが閾値未達" in prompt:
            return "architect scheduler の観点で一貫性を保って修復した回答です。"
        return "これは矛盾を含む初回回答です。"

    r = loop.run(context, llm_fn)
    assert calls["n"] >= 2
    assert r["stabilized"] is True
    assert r["loops_used"] >= 2
    assert "architect" in str(r["output"])
