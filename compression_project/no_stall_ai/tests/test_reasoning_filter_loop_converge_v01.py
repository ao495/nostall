from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.reasoning.reasoning_filter_loop import ReasoningFilterLoop


def test_reasoning_filter_loop_converge_v01_mode(tmp_path: Path) -> None:
    loop = ReasoningFilterLoop(mode="converge_v01")

    drifts = iter([0.82, 0.56, 0.39, 0.385])
    trace_out = tmp_path / "convergence_trace_v01.json"
    context = {
        "prompt": "収束する回答を生成せよ",
        "convergence_max_iter": 5,
        "drift_threshold": 0.4,
        "delta_drift_eps": 0.01,
        "coherence_threshold": 0.8,
        "coherence_evaluator": lambda *_: 0.92,
        "drift_evaluator": lambda *_: next(drifts),
        "contradiction_evaluator": lambda *_: 0,
        "convergence_trace_output_path": str(trace_out),
    }

    def llm_fn(_prompt: str) -> str:
        return "candidate"

    r = loop.run(context, llm_fn)
    assert r["stabilized"] is True
    assert r["loops_used"] == 4
    assert isinstance(r["sensor_trace"], list)
    assert len(r["sensor_trace"]) == 4
    assert "convergence_result" in r
    assert trace_out.exists()

    payload = json.loads(trace_out.read_text(encoding="utf-8"))
    assert payload.get("mode") == "converge_v01"
    assert payload.get("converged") is True
    assert payload.get("iterations_count") == 4
    assert isinstance(payload.get("iterations"), list)
