from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload


def test_lambda_panels_are_present() -> None:
    records = [
        {
            "node": "n1",
            "mini_id": "m1",
            "strategy_mode": "research_opt",
            "success": True,
            "output_schema_ok": True,
            "safe_fallback_used": False,
            "failure_type": "none",
            "router_dominant_cause": "sigma_drop",
            "patch_strategy": "schema_clamp",
            "timestamp": "2026-02-14T10:00:00+00:00",
            "lambda_seq_used": 0.22,
            "metrics": {"sigma_after": 0.9},
        },
        {
            "node": "n2",
            "mini_id": "m1",
            "strategy_mode": "robust_opt",
            "success": False,
            "output_schema_ok": False,
            "safe_fallback_used": True,
            "failure_type": "output_schema_mismatch",
            "router_dominant_cause": "law_reject",
            "patch_strategy": "minimal_safety",
            "timestamp": "2026-02-14T11:00:00+00:00",
            "lambda_seq_used": 0.08,
            "metrics": {"sigma_after": 0.6},
        },
    ]
    payload = build_payload(records, bucket_type="hour")
    panels = payload["panels"]
    assert "lambda_seq_stats" in panels
    assert "lambda_seq_by_mode" in panels
    assert "lambda_seq_by_cause" in panels
    assert "lambda_seq_timeline" in panels
    assert panels["correlations"].get("lambda_seq_vs_success_corr") is not None

