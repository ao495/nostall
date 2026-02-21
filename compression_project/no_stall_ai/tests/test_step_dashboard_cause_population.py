from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload


def test_step_dashboard_router_cause_panel_populated() -> None:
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
                "metrics": {"sigma_after": 0.91},
            }
        ],
        bucket_type="hour",
    )
    rows = payload["panels"]["router_cause_metrics"]
    assert isinstance(rows, list)
    assert rows
    assert rows[0]["cause"] == "sigma_drop"

