from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_plan import build_scheduler_plan


def _write(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_scheduler_plan_zero_drift_defrost_override(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    zero = tmp_path / "zero_api_daily_stats.json"
    longi = tmp_path / "kernel_longitudinal_stats.json"
    out = tmp_path / "scheduler_plan.json"

    _write(status, {"summary": {"failed": 0}, "tasks": []})
    _write(heal, {"summary": {"retry_failed": 0}})
    # high stability normally selects fast, but defrost should override to safe
    history.write_text(
        json.dumps(
            {
                "date": "2026-02-19",
                "evolution_reasoning_stability": "high",
                "evolution_reasoning_stability_avg_7d": 0.90,
                "evolution_zero_drift_state": "defrost",
                "evolution_zero_drift_defrost_mode": "safe",
                "evolution_zero_drift_defrost_reason": "manual-test-defrost",
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    _write(zero, {"match_rate": 0.85})
    _write(
        longi,
        {
            "drift": {"variance": [0.05]},
            "role_ratios": {"explorer": [0.34], "stabilizer": [0.33], "evaluator": [0.33]},
            "revision": {"applied": [0], "rejected": [0], "hold": [0]},
        },
    )

    build_scheduler_plan(
        status_json=status,
        heal_json=heal,
        history_jsonl=history,
        zero_api_json=zero,
        longitudinal_json=longi,
        output_json=out,
    )
    payload = json.loads(out.read_text(encoding="utf-8"))
    trace = payload.get("decision_trace", {})
    assert payload["reasoning_mode_selected"] == "safe"
    assert "zero_drift_defrost" in payload["reasoning_mode_reason"]
    assert trace.get("zero_drift_defrost") is True
    assert trace.get("zero_drift_defrost_mode") == "safe"

