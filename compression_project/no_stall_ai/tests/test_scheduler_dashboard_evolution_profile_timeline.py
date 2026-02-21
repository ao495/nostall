from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_evolution_panel_profile_timeline_rendered_and_ordered(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    apply_json = tmp_path / "scheduler_apply_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    mini_trace = tmp_path / "mini_decision_trace.jsonl"
    mini_health = tmp_path / "mini_trace_health.json"
    mini_feedback = tmp_path / "mini_feedback_report.json"
    evolution = tmp_path / "evolution_control_decision.json"
    out = tmp_path / "scheduler_dashboard.html"

    status.write_text(json.dumps({"summary": {"total": 1, "success": 1, "failed": 0}, "tasks": []}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retried": 0, "retry_success": 0, "retry_failed": 0}, "retry_attempts": []}), encoding="utf-8")
    plan.write_text(json.dumps({"inputs": {}, "proposed_changes": [], "decision_trace": {"components": {}, "weights": {}}}), encoding="utf-8")
    apply_json.write_text(json.dumps({"summary": {"applied_count": 0}, "guard": {}}), encoding="utf-8")
    mini_trace.write_text("", encoding="utf-8")
    mini_health.write_text(json.dumps({"ok": True, "warnings": [], "errors": []}), encoding="utf-8")
    mini_feedback.write_text(json.dumps({"applied": False, "beta": 0.0, "guard_reasons": []}), encoding="utf-8")
    evolution.write_text(
        json.dumps({"profile": "aggressive", "mode": "boost", "targets": {"alpha": 0.06, "beta": 0.10}}, ensure_ascii=False),
        encoding="utf-8",
    )
    rows = [
        {"date": "2026-02-16", "evolution_profile": "safe"},
        {"date": "2026-02-17", "evolution_profile": "safe"},
        {"date": "2026-02-18", "evolution_profile": "balanced"},
        {"date": "2026-02-19", "evolution_profile": "aggressive"},
    ]
    history.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")

    build_scheduler_dashboard(
        status_json=status,
        heal_json=heal,
        plan_json=plan,
        apply_json=apply_json,
        history_jsonl=history,
        mini_trace_jsonl=mini_trace,
        mini_trace_health_json=mini_health,
        mini_feedback_json=mini_feedback,
        evolution_control_json=evolution,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "Recent Profile Changes" in html
    assert "●</span><span class='ng'>aggressive</span><span style='color:#5b6577'>(2026-02-19)</span>" in html
    assert "●</span><span class='ok'>balanced</span><span style='color:#5b6577'>(2026-02-18)</span>" in html
    assert "●</span><span class='info'>safe</span><span style='color:#5b6577'>(2026-02-16)</span>" in html
    i_ag = html.find("(2026-02-19)")
    i_bal = html.find("(2026-02-18)")
    i_safe = html.find("(2026-02-16)")
    assert 0 <= i_ag < i_bal < i_safe
