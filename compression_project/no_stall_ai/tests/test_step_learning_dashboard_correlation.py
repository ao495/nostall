from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload, render_html


def test_step_learning_dashboard_contains_cross_panels() -> None:
    payload = build_payload(
        [
            {
                "node": "n1",
                "mini_id": "m1",
                "strategy_mode": "research_opt",
                "success": True,
                "output_schema_ok": True,
                "safe_fallback_used": False,
                "failure_type": "none",
                "router_dominant_cause": "sigma_drop",
                "timestamp": "2026-02-14T10:00:00+00:00",
                "metrics": {"sigma_after": 0.9, "law_score": 0.7, "cost": 1.1, "drift_after": 0.02},
            },
            {
                "node": "n2",
                "mini_id": "m2",
                "strategy_mode": "robust_opt",
                "success": False,
                "output_schema_ok": False,
                "safe_fallback_used": True,
                "failure_type": "constraint_violation",
                "router_dominant_cause": "law_reject",
                "timestamp": "2026-02-14T11:00:00+00:00",
                "metrics": {"sigma_after": 0.4, "law_score": 0.3, "cost": 2.1, "drift_after": 0.2},
            },
        ],
        bucket_type="hour",
    )
    panels = payload["panels"]
    assert "mode_failure_heatmap" in panels
    assert "router_cause_metrics" in panels
    assert "patch_effect_by_cause" in panels
    assert "correlations" in panels
    html = render_html(payload)
    assert "Mode x FailureType Heatmap" in html
    assert "Router DominantCause x Step Metrics" in html
    assert "Patch Effect x Router Cause" in html
    assert "Correlation Explorer" in html

