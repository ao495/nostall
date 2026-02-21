from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_scheduler_dashboard_convergence_trace_panel_v01(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    apply_json = tmp_path / "scheduler_apply_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    mini_trace = tmp_path / "mini_decision_trace.jsonl"
    mini_health = tmp_path / "mini_trace_health.json"
    mini_feedback = tmp_path / "mini_feedback_report.json"
    evolution = tmp_path / "evolution_control_decision.json"
    convergence = tmp_path / "convergence_trace_v01.json"
    convergence_hist = tmp_path / "convergence_trace_history_v01.jsonl"
    convergence_anomaly = tmp_path / "convergence_anomaly_v03.json"
    convergence_drift = tmp_path / "convergence_drift_forecast_v04.json"
    convergence_drift_history = tmp_path / "convergence_drift_history_v04.jsonl"
    convergence_self_heal = tmp_path / "convergence_self_heal_v06.json"
    convergence_self_heal_applied = tmp_path / "convergence_self_heal_applied_v061.json"
    convergence_self_heal_outcome = tmp_path / "convergence_self_heal_outcome_v062.json"
    convergence_self_heal_policy = tmp_path / "convergence_self_heal_policy_v063.json"
    convergence_civilization_insight = tmp_path / "convergence_parallel_civilization_insight_v21.json"
    convergence_civilization_insight_trend = tmp_path / "convergence_parallel_civilization_insight_trend_v211.json"
    convergence_parallel_multi_compare = tmp_path / "convergence_parallel_multi_compare_v22.json"
    convergence_parallel_civilization_gene = tmp_path / "convergence_parallel_civilization_gene_v23.json"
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
    convergence.write_text(
        json.dumps(
            {
                "iterations": [
                    {"iter": 0, "drift": 0.81, "coherence": 0.41, "contradiction": 1, "delta_drift": None},
                    {"iter": 1, "drift": 0.63, "coherence": 0.52, "contradiction": 1, "delta_drift": -0.18},
                    {"iter": 2, "drift": 0.41, "coherence": 0.67, "contradiction": 0, "delta_drift": -0.22},
                    {"iter": 3, "drift": 0.39, "coherence": 0.81, "contradiction": 0, "delta_drift": -0.02},
                ],
                "converged": True,
                "iterations_count": 4,
                "final_output_excerpt": "final-output",
            }
        ),
        encoding="utf-8",
    )
    convergence_hist.write_text(
        "\n".join(
            json.dumps(
                {
                    "timestamp": f"2026-02-{14+i:02d}T00:00:00+00:00",
                    "stability_score": 0.70 + (0.02 * i),
                    "final_quality_score": 0.72 + (0.01 * i),
                    "steps_score": 0.60 + (0.01 * i),
                },
                ensure_ascii=False,
            )
            for i in range(7)
        )
        + "\n",
        encoding="utf-8",
    )
    convergence_anomaly.write_text(
        json.dumps(
            {
                "status": "Warning",
                "instant_drop": True,
                "downward_trend": False,
                "component_anomaly": {"variance": True, "monotonicity": False, "contradiction": False},
                "reasons": ["instant_drop", "component_variance"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    convergence_drift.write_text(
        json.dumps(
            {
                "level": "Medium",
                "likelihood": 0.58,
                "drivers": ["stability_drop", "anomaly_boost"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    convergence_drift_history.write_text(
        "\n".join(
            json.dumps(
                {
                    "timestamp": f"2026-02-{14+i:02d}T00:00:00+00:00",
                    "likelihood": 0.40 + (0.03 * i),
                    "level": "Medium" if i >= 3 else "Low",
                },
                ensure_ascii=False,
            )
            for i in range(7)
        )
        + "\n",
        encoding="utf-8",
    )
    convergence_self_heal.write_text(
        json.dumps(
            {
                "triggered": True,
                "severity": "medium",
                "action": "soft_reconverge",
                "reasons": ["warning_or_accelerating_drift"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    convergence_self_heal_applied.write_text(
        json.dumps(
            {
                "triggered": True,
                "applied": {
                    "rerun_converge_v01": True,
                    "reset_filter_weights": False,
                    "heal_depth_boost": 1,
                    "max_retries_per_task": 2,
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    convergence_self_heal_outcome.write_text(
        json.dumps(
            {
                "triggered": True,
                "outcome": "partial",
                "delta": {
                    "likelihood": -0.031,
                    "level_score": -1,
                    "anomaly_score": 1,
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    convergence_self_heal_policy.write_text(
        json.dumps(
            {
                "version": "v0.7",
                "sample_count": 12,
                "over_treatment_risk": "medium",
                "recommended_policy": {
                    "depth_boost_bias": 0.80,
                    "reset_preference": 0.20,
                    "rerun_priority": 0.60,
                    "guard_max_depth_boost": 2,
                },
                "effectiveness_summary": {"overall_success": 0.67},
                "driver_policy": {
                    "variance_up": {
                        "sample_count": 8,
                        "avg_effectiveness": 0.72,
                        "prefer_depth_boost2": True,
                        "prefer_reset": False,
                    }
                },
                "detected_patterns": ["driver:variance_up -> depth_boost>=2 effective"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    convergence_civilization_insight.write_text(
        json.dumps(
            {
                "version": "v2.1",
                "status": "watch",
                "flags": ["dominance_risk"],
                "recommendation": "increase_mutation_or_survivor_diversity",
                "metrics": {
                    "generation": 2,
                    "population_size": 10,
                    "diversity_ratio": 0.40,
                    "dominance_gap": 0.33,
                    "newborn_ratio": 0.20,
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    convergence_civilization_insight_trend.write_text(
        json.dumps(
            {
                "version": "v2.1.2",
                "sample_count": 7,
                "collapse_risk": 0.74,
                "latest": {"overall_stability": 0.62},
                "avg_7d": {"overall_stability": 0.58},
                "slopes_7d": {"overall_stability": 0.012},
                "trend_flags": ["stabilizing"],
                "trend_adjustments": {
                    "mode": "normal",
                    "depth_limit": 2,
                    "reset_boost": 0.38,
                    "branch_bias": "balanced",
                },
                "trend": {
                    "labels": ["02-14", "02-15", "02-16", "02-17", "02-18", "02-19", "02-20"],
                    "diversity_risk": [0.5, 0.45, 0.42, 0.39, 0.36, 0.33, 0.30],
                    "bias_risk": [0.4, 0.39, 0.37, 0.35, 0.34, 0.32, 0.31],
                    "pressure_risk": [0.3, 0.30, 0.29, 0.28, 0.27, 0.27, 0.26],
                    "overall_stability": [0.50, 0.52, 0.54, 0.56, 0.58, 0.60, 0.62],
                    "status": ["watch", "watch", "watch", "watch", "watch", "healthy", "healthy"],
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    convergence_parallel_multi_compare.write_text(
        json.dumps(
            {
                "version": "v2.2",
                "profiles": [
                    {
                        "profile": "baseline",
                        "composite_score": 0.731,
                        "selected_score": 0.812,
                        "winner_contributions": {
                            "policy_net": 0.010,
                            "evolution_net": 0.005,
                            "civilization_trend_net": 0.002,
                            "driver_affinity_net": 0.004,
                        },
                    },
                    {
                        "profile": "regulation_heavy",
                        "composite_score": 0.845,
                        "selected_score": 0.861,
                        "winner_contributions": {
                            "policy_net": 0.030,
                            "evolution_net": 0.020,
                            "civilization_trend_net": 0.015,
                            "driver_affinity_net": 0.010,
                        },
                    },
                    {
                        "profile": "free_evolution",
                        "composite_score": 0.662,
                        "selected_score": 0.790,
                        "winner_contributions": {
                            "policy_net": -0.005,
                            "evolution_net": 0.012,
                            "civilization_trend_net": -0.010,
                            "driver_affinity_net": 0.002,
                        },
                    },
                ],
                "winner": {
                    "profile": "regulation_heavy",
                    "composite_score": 0.845,
                    "selected_score": 0.861,
                    "selected_branch_id": "B003",
                    "insight_status": "healthy",
                    "winner_contributions": {
                        "policy_net": 0.030,
                        "evolution_net": 0.020,
                        "civilization_trend_net": 0.015,
                        "driver_affinity_net": 0.010,
                    },
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    convergence_parallel_civilization_gene.write_text(
        json.dumps(
            {
                "version": "v2.3",
                "winner_profile": "regulation_heavy",
                "winner_branch_id": "B003",
                "dominant_gene": {"gene": "policy", "value": 0.030, "strength": 0.030, "direction": "positive"},
                "contribution_summary": {"stability_index": 0.820},
                "trait_signature": ["conservative", "reset_heavy", "name:conservative"],
                "explanation": "winner=regulation_heavy, dominant_gene=policy, stability_index=0.820, traits=conservative",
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
        mini_trace_health_json=mini_health,
        mini_feedback_json=mini_feedback,
        evolution_control_json=evolution,
        convergence_trace_json=convergence,
        convergence_trace_history_jsonl=convergence_hist,
        convergence_anomaly_json=convergence_anomaly,
        convergence_drift_forecast_json=convergence_drift,
        convergence_drift_history_jsonl=convergence_drift_history,
        convergence_self_heal_json=convergence_self_heal,
        convergence_self_heal_applied_json=convergence_self_heal_applied,
        convergence_self_heal_outcome_json=convergence_self_heal_outcome,
        convergence_self_heal_policy_json=convergence_self_heal_policy,
        convergence_parallel_civilization_insight_json=convergence_civilization_insight,
        convergence_parallel_civilization_insight_trend_json=convergence_civilization_insight_trend,
        convergence_parallel_multi_compare_json=convergence_parallel_multi_compare,
        convergence_parallel_civilization_gene_json=convergence_parallel_civilization_gene,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "Output Convergence Trace (v0.1)" in html
    assert "convergenceTraceChart" in html
    assert "final-output" in html
    assert "converged" in html
    assert "stability_score" in html
    assert "monotonicity" in html
    assert "Convergence Stability Trend (7 days)" in html
    assert "convergenceStabilityTrendChart" in html
    assert "anomaly_status(v0.3)" in html
    assert "Warning" in html
    assert "drift_forecast(v0.4)" in html
    assert "Medium" in html
    assert "Drift Likelihood Trend (7 days)" in html
    assert "convergenceDriftTrendChart" in html
    assert "slope_7d" in html
    assert "self_heal(v0.6)" in html
    assert "soft_reconverge" in html
    assert "applied: rerun=true" in html
    assert "max_retries=2" in html
    assert "self_heal_outcome(v0.6.2)" in html
    assert "partial" in html
    assert "delta_like=-0.031" in html
    assert "self_heal_policy(v0.7)" in html
    assert "overall_success=0.670" in html
    assert "samples=12" in html
    assert "over_treatment=medium" in html
    assert "guard_depth=2" in html
    assert "depth_bias=0.800" in html
    assert "top_driver=variance_up" in html
    assert "civilization_insight(v2.1)" in html
    assert "dominance_risk" in html
    assert "generation=2" in html
    assert "civilization_insight_trend(v2.1.2)" in html
    assert "collapse_risk=0.740" in html
    assert "stabilizing" in html
    assert "parallel_civilization_compare(v2.2)" in html
    assert "winner=regulation_heavy" in html
    assert "composite=0.845" in html
    assert "profiles=3" in html
    assert "winner_margin=+0.114" in html
    assert "decision_confidence=medium" in html
    assert "winner regulation_heavy: composite=0.845" in html
    assert "driver_contrib: policy=+0.030, evolution=+0.020, civilization_trend=+0.015, driver_affinity=+0.010" in html
    assert "civilization_gene(v2.3)" in html
    assert "dominant_gene=policy (+0.030)" in html
    assert "stability_index=0.820" in html
    assert "Parallel Civilization Comparison (v2.2)" in html
    assert "<th>rank</th><th>profile</th><th>composite</th><th>selected</th><th>status</th><th>flags</th><th>gene</th>" in html
    assert "policy+evolution" in html
    assert "civilizationInsightTrendChart" in html
    assert "0.8100" in html
    assert "0.5200" in html
