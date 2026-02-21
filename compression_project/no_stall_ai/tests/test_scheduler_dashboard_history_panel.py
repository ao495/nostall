from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_scheduler_dashboard_includes_history_panel(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    history = tmp_path / "scheduler_history.jsonl"
    out = tmp_path / "scheduler_dashboard.html"

    status.write_text('{"summary":{"total":1,"success":1,"failed":0},"tasks":[]}', encoding="utf-8")
    heal.write_text('{"summary":{"retried":0,"retry_success":0,"retry_failed":0},"retry_attempts":[]}', encoding="utf-8")
    plan.write_text('{"inputs":{"zero_api_match_rate":0.9},"proposed_changes":[]}', encoding="utf-8")
    history.write_text(
        '{"date":"2026-02-18","failure_count":1,"heal_count":1,"heal_success":1,"avg_plan_shift_minutes":-15,"auto_apply_count":0,"decision_trace_weighted_score":0.1,"decision_trace_final_shift_minutes":-15,"decision_trace_reason":"x","decision_trace_components":{"drift_variance":1.2}}\n'
        '{"date":"2026-02-19","failure_count":0,"heal_count":0,"heal_success":0,"avg_plan_shift_minutes":0,"auto_apply_count":1,"decision_trace_weighted_score":0.2,"decision_trace_final_shift_minutes":15,"decision_trace_reason":"y","decision_trace_components":{"match_rate":0.3}}\n',
        encoding="utf-8",
    )

    build_scheduler_dashboard(
        status_json=status,
        heal_json=heal,
        plan_json=plan,
        history_jsonl=history,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "7–14 day History" in html
    assert "failure_count" in html
    assert "2026-02-19" in html
    assert "Decision Trace Timeline (7–14 days)" in html
    assert "Decision Trace Components Heatmap (7–14 days)" in html
