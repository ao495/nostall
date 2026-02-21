from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload


def test_fusion_constellation_and_path_panels_present() -> None:
    records = [
        {
            "node": "n1",
            "mini_id": "m1",
            "strategy_mode": "research_opt",
            "router_dominant_cause": "sigma_drop",
            "success": True,
            "output_schema_ok": True,
            "safe_fallback_used": False,
            "failure_type": "none",
            "patch_strategy": "schema_clamp",
            "fusion_mode_used": "research_opt",
            "fusion_cause_used": "sigma_drop",
            "fusion_terms_used": "success=0.5|failure=-0.4|drift=0.2|violation=-0.3",
            "fusion_prior_used": 0.15,
            "timestamp": "2026-02-14T10:00:00+00:00",
            "metrics": {"sigma_after": 0.9},
        },
        {
            "node": "n2",
            "mini_id": "m1",
            "strategy_mode": "research_opt",
            "router_dominant_cause": "sigma_drop",
            "success": False,
            "output_schema_ok": False,
            "safe_fallback_used": True,
            "failure_type": "constraint_violation",
            "patch_strategy": "constraint_repair",
            "fusion_mode_used": "research_opt",
            "fusion_cause_used": "sigma_drop",
            "fusion_terms_used": "success=0.6|failure=-0.5|drift=0.3|violation=-0.4",
            "fusion_prior_used": 0.05,
            "timestamp": "2026-02-14T11:00:00+00:00",
            "metrics": {"sigma_after": 0.7},
        },
    ]
    payload = build_payload(records, bucket_type="hour")
    panels = payload["panels"]
    assert "fusion_constellation" in panels
    assert "fusion_path_timeline" in panels
    assert panels["fusion_constellation"]["points"]
