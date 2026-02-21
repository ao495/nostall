from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_plan import build_scheduler_plan


def _write(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_scheduler_plan_reflects_evolution_speed_fields(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    zero = tmp_path / "zero_api_daily_stats.json"
    longi = tmp_path / "kernel_longitudinal_stats.json"
    out = tmp_path / "scheduler_plan.json"

    _write(status, {"summary": {"failed": 0}, "tasks": []})
    _write(heal, {"summary": {"retry_failed": 0}})
    history.write_text(
        json.dumps(
            {
                "date": "2026-02-19",
                "evolution_reasoning_stability": "mid",
                "evolution_speed": "slowdown",
                "evolution_speed_reason": "zero_drift_degraded",
                "evolution_speed_reason_flip_level": "flip_freq_lv2",
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    _write(zero, {"match_rate": 0.8})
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
    assert payload.get("inputs", {}).get("evolution_speed") == "slowdown"
    assert payload.get("inputs", {}).get("evolution_speed_reason") == "zero_drift_degraded"
    assert payload.get("inputs", {}).get("evolution_speed_reason_flip_level") == "flip_freq_lv2"
    trace = payload.get("decision_trace", {})
    assert trace.get("evolution_speed") == "slowdown"
    assert trace.get("evolution_speed_reason") == "zero_drift_degraded"
    assert trace.get("evolution_speed_reason_flip_level") == "flip_freq_lv2"
