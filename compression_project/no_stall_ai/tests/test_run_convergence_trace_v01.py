from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.reasoning.run_convergence_trace_v01 import run_convergence_trace_v01


def test_run_convergence_trace_v01_writes_trace(tmp_path: Path) -> None:
    plan = tmp_path / "scheduler_plan.json"
    out = tmp_path / "convergence_trace_v01.json"
    hist = tmp_path / "convergence_trace_history_v01.jsonl"
    plan.write_text(
        json.dumps(
            {
                "summary": "scheduler cycle",
                "decision_trace": {"reason": "test"},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    result = run_convergence_trace_v01(plan_json=plan, output_json=out)
    assert isinstance(result, dict)
    assert out.exists()

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload.get("mode") == "converge_v01"
    assert isinstance(payload.get("iterations"), list)
    assert payload.get("iterations_count", 0) >= 1

    # history append path is handled in CLI utility, so emulate the append call by running module entry style
    from no_stall_ai.no_stall.reasoning.run_convergence_trace_v01 import _append_trace_history
    _append_trace_history(history_jsonl=hist, output_json=out, result=result)
    assert hist.exists()
    lines = [ln for ln in hist.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert "stability_score" in entry
    assert "final_quality_score" in entry
