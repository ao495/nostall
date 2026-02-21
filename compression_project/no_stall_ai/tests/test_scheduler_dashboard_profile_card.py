from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def _write_common_files(base: Path) -> dict[str, Path]:
    status = base / "scheduler_status.json"
    heal = base / "scheduler_heal_result.json"
    plan = base / "scheduler_plan.json"
    apply_json = base / "scheduler_apply_result.json"
    history = base / "scheduler_history.jsonl"
    mini_trace = base / "mini_decision_trace.jsonl"
    mini_health = base / "mini_trace_health.json"
    mini_feedback = base / "mini_feedback_report.json"
    evolution = base / "evolution_control_decision.json"
    out = base / "scheduler_dashboard.html"

    status.write_text(json.dumps({"summary": {"total": 1, "success": 1, "failed": 0}, "tasks": []}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retried": 0, "retry_success": 0, "retry_failed": 0}, "retry_attempts": []}), encoding="utf-8")
    plan.write_text(json.dumps({"inputs": {}, "proposed_changes": [], "decision_trace": {"components": {}, "weights": {}}}), encoding="utf-8")
    apply_json.write_text(json.dumps({"summary": {"applied_count": 0}, "guard": {}}), encoding="utf-8")
    history.write_text("", encoding="utf-8")
    mini_trace.write_text("", encoding="utf-8")
    mini_health.write_text(json.dumps({"ok": True, "warnings": [], "errors": []}), encoding="utf-8")
    mini_feedback.write_text(json.dumps({"applied": False, "beta": 0.0, "guard_reasons": []}), encoding="utf-8")
    return {
        "status": status,
        "heal": heal,
        "plan": plan,
        "apply": apply_json,
        "history": history,
        "mini_trace": mini_trace,
        "mini_health": mini_health,
        "mini_feedback": mini_feedback,
        "evolution": evolution,
        "out": out,
    }


def test_scheduler_dashboard_profile_card_safe_color(tmp_path: Path) -> None:
    p = _write_common_files(tmp_path)
    p["evolution"].write_text(json.dumps({"profile": "safe", "mode": "normal", "targets": {"alpha": 0.03, "beta": 0.02}}), encoding="utf-8")
    build_scheduler_dashboard(
        status_json=p["status"],
        heal_json=p["heal"],
        plan_json=p["plan"],
        apply_json=p["apply"],
        history_jsonl=p["history"],
        mini_trace_jsonl=p["mini_trace"],
        mini_trace_health_json=p["mini_health"],
        mini_feedback_json=p["mini_feedback"],
        evolution_control_json=p["evolution"],
        output_html=p["out"],
    )
    html = p["out"].read_text(encoding="utf-8")
    assert "evolution_profile" in html
    assert "safe" in html
    assert 'class="v info"' in html


def test_scheduler_dashboard_profile_card_aggressive_color(tmp_path: Path) -> None:
    p = _write_common_files(tmp_path)
    p["evolution"].write_text(
        json.dumps({"profile": "aggressive", "mode": "boost", "targets": {"alpha": 0.06, "beta": 0.10}}),
        encoding="utf-8",
    )
    build_scheduler_dashboard(
        status_json=p["status"],
        heal_json=p["heal"],
        plan_json=p["plan"],
        apply_json=p["apply"],
        history_jsonl=p["history"],
        mini_trace_jsonl=p["mini_trace"],
        mini_trace_health_json=p["mini_health"],
        mini_feedback_json=p["mini_feedback"],
        evolution_control_json=p["evolution"],
        output_html=p["out"],
    )
    html = p["out"].read_text(encoding="utf-8")
    assert "aggressive" in html
    assert 'class="v ng"' in html
