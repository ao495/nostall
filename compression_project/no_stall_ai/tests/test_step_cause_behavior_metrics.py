from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload


def test_step_cause_behavior_metrics_include_cause_mode_matrix() -> None:
    payload = build_payload(
        [
            {
                "node": "n1",
                "mini_id": "m1",
                "strategy_mode": "research_opt",
                "router_mode": "robust_opt",
                "router_dominant_cause": "sigma_drop",
                "success": True,
                "output_schema_ok": True,
                "safe_fallback_used": False,
                "failure_type": "none",
                "timestamp": "2026-02-14T10:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            },
            {
                "node": "n2",
                "mini_id": "m2",
                "strategy_mode": "creative_opt",
                "router_mode": "creative_opt",
                "router_dominant_cause": "law_reject",
                "success": False,
                "output_schema_ok": False,
                "safe_fallback_used": True,
                "failure_type": "constraint_violation",
                "timestamp": "2026-02-14T11:00:00+00:00",
                "metrics": {"sigma_after": 0.4},
            },
        ],
        bucket_type="hour",
    )
    matrix = payload["panels"]["cause_mode_matrix"]
    assert "causes" in matrix
    assert "router_modes" in matrix
    assert "matrix" in matrix
    assert matrix["causes"]
    assert matrix["router_modes"]

