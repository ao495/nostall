from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_history import build_scheduler_history


def test_scheduler_history_saves_evolution_profile(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    apply_json = tmp_path / "scheduler_apply_result.json"
    mini_feedback = tmp_path / "mini_feedback_report.json"
    mini_health = tmp_path / "mini_trace_health.json"
    evolution = tmp_path / "evolution_control_decision.json"
    history = tmp_path / "scheduler_history.jsonl"

    status.write_text(json.dumps({"summary": {"failed": 0}}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retried": 0, "retry_success": 0}}), encoding="utf-8")
    plan.write_text(
        json.dumps({"decision_trace": {"weighted_score": 0.2, "final_shift_minutes": 0, "components": {}, "weights": {}}}),
        encoding="utf-8",
    )
    apply_json.write_text(json.dumps({"summary": {"applied_count": 0}, "decision": "proposal_only"}), encoding="utf-8")
    mini_feedback.write_text(json.dumps({"applied": False, "beta": 0.0}), encoding="utf-8")
    mini_health.write_text(json.dumps({"ok": True, "warnings": [], "errors": []}), encoding="utf-8")
    evolution.write_text(
        json.dumps({"profile": "safe", "mode": "normal", "targets": {"alpha": 0.03, "beta": 0.02}}, ensure_ascii=False),
        encoding="utf-8",
    )

    build_scheduler_history(
        status_json=status,
        heal_json=heal,
        plan_json=plan,
        apply_json=apply_json,
        mini_feedback_json=mini_feedback,
        mini_trace_health_json=mini_health,
        evolution_control_json=evolution,
        history_jsonl=history,
        keep_days=14,
        snapshot_date="2026-02-19",
    )

    rows = [json.loads(x) for x in history.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 1
    assert rows[0]["evolution_profile"] == "safe"
