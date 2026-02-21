from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_scheduler_dashboard_phase_indicator_v061(tmp_path: Path) -> None:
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
    pd_v06 = tmp_path / "decision_equilibrium_v06.json"
    pd_hist = tmp_path / "parallel_decision_history_v01.jsonl"
    out = tmp_path / "scheduler_dashboard.html"

    status.write_text(json.dumps({"summary": {"total": 1, "success": 1, "failed": 0}, "tasks": []}), encoding="utf-8")
    heal.write_text(
        json.dumps({"summary": {"retried": 0, "retry_success": 0, "retry_failed": 0}, "retry_attempts": []}),
        encoding="utf-8",
    )
    plan.write_text(json.dumps({"inputs": {}, "proposed_changes": []}), encoding="utf-8")
    apply_json.write_text(json.dumps({"summary": {"applied_count": 0}, "guard": {}}), encoding="utf-8")
    history.write_text(json.dumps({"date": "2026-02-20"}) + "\n", encoding="utf-8")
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
                "selected": {"id": "balanced", "score": 0.90},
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
                    "prev_lr": {"alpha": 0.03, "beta": 0.03, "gamma": 0.03},
                    "raw_lr": {"alpha": 0.04, "beta": 0.04, "gamma": 0.04},
                    "used_lr": {"alpha": 0.033, "beta": 0.037, "gamma": 0.049},
                    "corr_alpha_stability": 0.8,
                    "corr_beta_drift": 0.7,
                    "corr_gamma_risk": 0.9,
                    "phase_lr_multiplier": 0.7,
                },
                "phase": {
                    "phase": "stable",
                    "phase_score": 0.82,
                    "lr_multiplier": 0.7,
                    "transition_applied": True,
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    pd_v06.write_text(
        json.dumps(
            {
                "version": "v0.6",
                "equilibrium": {
                    "alpha": {"delta_lr": 0.003, "var_lr": 0.0002, "delta_weight": 0.004, "score": 0.82},
                    "beta": {"delta_lr": 0.004, "var_lr": 0.0003, "delta_weight": 0.005, "score": 0.80},
                    "gamma": {"delta_lr": 0.005, "var_lr": 0.0004, "delta_weight": 0.006, "score": 0.79},
                    "equilibrium_score": 0.803,
                    "phase": "stable",
                },
            }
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
        parallel_decision_equilibrium_v06_json=pd_v06,
        parallel_decision_history_jsonl=pd_hist,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "Decision Phase" in html
    assert "Phase Score" in html
    assert "Phase LR Multiplier" in html
    assert "Phase Transition" in html
    assert "stable" in html
