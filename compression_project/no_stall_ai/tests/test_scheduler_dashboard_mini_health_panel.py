from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def _write_base_inputs(tmp_path: Path) -> tuple[Path, Path, Path, Path, Path, Path, Path]:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    apply_json = tmp_path / "scheduler_apply_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    mini_trace = tmp_path / "mini_decision_trace.jsonl"
    out = tmp_path / "scheduler_dashboard.html"

    status.write_text(json.dumps({"summary": {"total": 1, "success": 1, "failed": 0}, "tasks": []}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retried": 0, "retry_success": 0, "retry_failed": 0}, "retry_attempts": []}), encoding="utf-8")
    plan.write_text(json.dumps({"inputs": {}, "proposed_changes": []}), encoding="utf-8")
    apply_json.write_text(json.dumps({"summary": {"applied_count": 0}, "guard": {}}), encoding="utf-8")
    history.write_text("", encoding="utf-8")
    mini_trace.write_text("", encoding="utf-8")
    return status, heal, plan, apply_json, history, mini_trace, out


def test_scheduler_dashboard_includes_mini_health_panel_ok(tmp_path: Path) -> None:
    status, heal, plan, apply_json, history, mini_trace, out = _write_base_inputs(tmp_path)
    health = tmp_path / "mini_trace_health.json"
    health.write_text(
        json.dumps(
            {
                "timestamp": "2026-02-19T00:00:00+00:00",
                "ok": True,
                "errors": [],
                "warnings": ["selector_score_low=0.09"],
                "stats": {"recent_rows": 20, "avg_policy_score_recent": 0.63},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    build_scheduler_dashboard(
        status_json=status,
        heal_json=heal,
        plan_json=plan,
        apply_json=apply_json,
        history_jsonl=history,
        mini_trace_jsonl=mini_trace,
        mini_trace_health_json=health,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "Mini Trace Health" in html
    assert "health_ok" in html
    assert "mini_health" in html
    assert "yellow" in html
    assert "selector_score_low=0.09" in html
    assert "avg_policy_score_recent" in html


def test_scheduler_dashboard_mini_health_panel_graceful_when_missing(tmp_path: Path) -> None:
    status, heal, plan, apply_json, history, mini_trace, out = _write_base_inputs(tmp_path)
    missing_health = tmp_path / "missing_mini_trace_health.json"

    build_scheduler_dashboard(
        status_json=status,
        heal_json=heal,
        plan_json=plan,
        apply_json=apply_json,
        history_jsonl=history,
        mini_trace_jsonl=mini_trace,
        mini_trace_health_json=missing_health,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "Mini Trace Health" in html
    assert "mini_health" in html
    assert "yellow" in html
    assert "no errors" in html
    assert "no warnings" in html


def test_scheduler_dashboard_mini_health_kpi_red_on_errors(tmp_path: Path) -> None:
    status, heal, plan, apply_json, history, mini_trace, out = _write_base_inputs(tmp_path)
    health = tmp_path / "mini_trace_health.json"
    health.write_text(
        json.dumps(
            {
                "timestamp": "2026-02-19T00:00:00+00:00",
                "ok": False,
                "errors": ["missing_mini_id=2"],
                "warnings": [],
                "stats": {"recent_rows": 10, "avg_policy_score_recent": 0.51},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    build_scheduler_dashboard(
        status_json=status,
        heal_json=heal,
        plan_json=plan,
        apply_json=apply_json,
        history_jsonl=history,
        mini_trace_jsonl=mini_trace,
        mini_trace_health_json=health,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "mini_health" in html
    assert "red" in html
    assert "missing_mini_id=2" in html
