from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_plan import build_scheduler_plan


def _write(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _build_base(tmp_path: Path) -> tuple[Path, Path, Path, Path, Path, Path]:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    zero = tmp_path / "zero_api_daily_stats.json"
    longi = tmp_path / "kernel_longitudinal_stats.json"
    out = tmp_path / "scheduler_plan.json"

    _write(status, {"summary": {"failed": 0}, "tasks": []})
    _write(heal, {"summary": {"retry_failed": 0}})
    _write(zero, {"match_rate": 0.8})
    _write(
        longi,
        {
            "drift": {"variance": [0.05]},
            "role_ratios": {"explorer": [0.34], "stabilizer": [0.33], "evaluator": [0.33]},
            "revision": {"applied": [0], "rejected": [0], "hold": [0]},
        },
    )
    return status, heal, history, zero, longi, out


def test_zero_drift_auto_triggered_by_safe_to_safe_ratio(tmp_path: Path) -> None:
    status, heal, history, zero, longi, out = _build_base(tmp_path)
    rows = [
        {"date": "2026-02-15", "reasoning_mode": "safe", "evolution_reasoning_stability": "mid"},
        {"date": "2026-02-16", "reasoning_mode": "safe", "evolution_reasoning_stability": "mid"},
        {"date": "2026-02-17", "reasoning_mode": "safe", "evolution_reasoning_stability": "mid"},
        {"date": "2026-02-18", "reasoning_mode": "stable", "evolution_reasoning_stability": "mid"},
        {"date": "2026-02-19", "reasoning_mode": "safe", "evolution_reasoning_stability": "mid"},
    ]
    history.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")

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
    assert payload.get("reasoning_mode_selected") == "zero_drift"
    assert trace.get("zero_drift_auto") is True
    assert "safe_to_safe_ratio" in trace.get("zero_drift_reason", "")


def test_zero_drift_not_triggered_when_conditions_not_met(tmp_path: Path) -> None:
    status, heal, history, zero, longi, out = _build_base(tmp_path)
    rows = [
        {"date": "2026-02-17", "reasoning_mode": "stable", "evolution_reasoning_stability": "mid"},
        {"date": "2026-02-18", "reasoning_mode": "fast", "evolution_reasoning_stability": "mid"},
        {"date": "2026-02-19", "reasoning_mode": "stable", "evolution_reasoning_stability": "mid"},
    ]
    history.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")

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
    assert payload.get("reasoning_mode_selected") == "stable"
    assert trace.get("zero_drift_auto") is False
    assert trace.get("zero_drift_reason", "") == ""
