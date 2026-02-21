from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_scheduler_dashboard_parallel_decision_v05_autolr_kpis(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    apply_json = tmp_path / "scheduler_apply_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    mini_trace = tmp_path / "mini_decision_trace.jsonl"
    mini_health = tmp_path / "mini_trace_health.json"
    mini_feedback = tmp_path / "mini_feedback_report.json"
    evolution = tmp_path / "evolution_control_decision.json"
    pd_v03 = tmp_path / "decision_plan_v03.json"
    pd_v05 = tmp_path / "decision_plan_v05.json"
    pd_hist = tmp_path / "parallel_decision_history_v01.jsonl"
    out = tmp_path / "scheduler_dashboard.html"

    status.write_text(json.dumps({"summary": {"total": 1, "success": 1, "failed": 0}, "tasks": []}), encoding="utf-8")
    heal.write_text(
        json.dumps({"summary": {"retried": 0, "retry_success": 0, "retry_failed": 0}, "retry_attempts": []}),
        encoding="utf-8",
    )
    plan.write_text(json.dumps({"inputs": {}, "proposed_changes": []}), encoding="utf-8")
    apply_json.write_text(json.dumps({"summary": {"applied_count": 0}, "guard": {}}), encoding="utf-8")
    history.write_text(json.dumps({"date": "2026-02-19"}) + "\n", encoding="utf-8")
    mini_trace.write_text("", encoding="utf-8")
    mini_health.write_text(json.dumps({"ok": True, "errors": [], "warnings": []}), encoding="utf-8")
    mini_feedback.write_text(json.dumps({"applied": False, "beta": 0.0, "guard_reasons": []}), encoding="utf-8")
    evolution.write_text(
        json.dumps({"mode": "normal", "targets": {}, "signals": {}, "trend": {}, "risk_flags": []}),
        encoding="utf-8",
    )
    pd_v03.write_text(
        json.dumps(
            {
                "selected": {"id": "balanced", "score": 0.901},
                "ranked": [],
                "snapshot_quality": {},
                "weights_before": {"alpha": 1.0, "beta": 0.5, "gamma": 0.7},
                "weights_after": {"alpha": 1.1, "beta": 0.45, "gamma": 0.75},
                "meta": {"version": "v0.3"},
            }
        ),
        encoding="utf-8",
    )
    pd_v05.write_text(
        json.dumps(
            {
                "version": "v0.5",
                "auto_lr": {
                    "prev_lr": {"alpha": 0.0300, "beta": 0.0310, "gamma": 0.0320},
                    "raw_lr": {"alpha": 0.0360, "beta": 0.0410, "gamma": 0.0520},
                    "used_lr": {"alpha": 0.0330, "beta": 0.0370, "gamma": 0.0490},
                    "corr_alpha_stability": 0.82,
                    "corr_beta_drift": 0.65,
                    "corr_gamma_risk": 0.91,
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    pd_hist.write_text(
        "\n".join(
            json.dumps(
                {
                    "timestamp": f"2026-02-{13 + i:02d}T00:00:00+00:00",
                    "weights_after": {"alpha": 1.00 + 0.01 * i, "beta": 0.50 + 0.01 * i, "gamma": 0.70 + 0.01 * i},
                    "avg_stability": 0.80 + 0.01 * i,
                    "avg_drift": 0.10 + 0.01 * i,
                    "avg_risk": 0.20 + 0.01 * i,
                    "used_lr_alpha": 0.030 + 0.001 * i,
                    "used_lr_beta": 0.040 + 0.001 * i,
                    "used_lr_gamma": 0.050 + 0.001 * i,
                },
                ensure_ascii=False,
            )
            for i in range(7)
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
        mini_trace_health_json=mini_health,
        mini_feedback_json=mini_feedback,
        evolution_control_json=evolution,
        parallel_decision_v03_json=pd_v03,
        parallel_decision_v05_json=pd_v05,
        parallel_decision_history_jsonl=pd_hist,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "used_lr_alpha" in html
    assert "used_lr_beta" in html
    assert "used_lr_gamma" in html
    assert "0.0330" in html
    assert "0.0370" in html
    assert "0.0490" in html
    assert "auto_lr_corr(alpha,beta,gamma)" in html
    assert "+0.820, +0.650, +0.910" in html
    assert "parallelDecisionLrTrendChart" in html
    assert "drawParallelDecisionLrTrendChart" in html
    assert "lr_alpha" in html
