from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_scheduler_dashboard_includes_mini_decision_trace_panel(tmp_path: Path) -> None:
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
    mini_trace.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "date": "2026-02-18",
                        "mini_id": "m1",
                        "role": "explorer",
                        "scheduler_policy_score": 0.62,
                        "scheduler_policy_bonus": 0.012,
                        "selector_score": 0.71,
                        "elite": False,
                        "retire": False,
                    },
                    ensure_ascii=False,
                ),
                json.dumps(
                    {
                        "date": "2026-02-19",
                        "mini_id": "m2",
                        "role": "stabilizer",
                        "scheduler_policy_score": 0.66,
                        "scheduler_policy_bonus": 0.018,
                        "selector_score": 0.75,
                        "elite": True,
                        "retire": False,
                    },
                    ensure_ascii=False,
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    build_scheduler_dashboard(
        status_json=status,
        heal_json=heal,
        plan_json=plan,
        apply_json=apply_json,
        history_jsonl=history,
        mini_trace_jsonl=mini_trace,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "Mini Decision Trace (v1.8-B)" in html
    assert "miniDecisionTraceChart" in html
    assert "avg_policy_score" in html
    assert "avg_policy_bonus" in html
    assert "avg_selector_score" in html
    assert "explorer" in html
    assert "stabilizer" in html

