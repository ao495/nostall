from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload


def test_patch_strategy_effectiveness_panel() -> None:
    dash = build_payload(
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
                "patch_strategy": "schema_clamp",
                "timestamp": "2026-02-14T10:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            },
            {
                "node": "n2",
                "mini_id": "m2",
                "strategy_mode": "research_opt",
                "success": False,
                "output_schema_ok": False,
                "safe_fallback_used": True,
                "failure_type": "constraint_violation",
                "router_dominant_cause": "law_reject",
                "patch_strategy": "constraint_repair",
                "timestamp": "2026-02-14T11:00:00+00:00",
                "metrics": {"sigma_after": 0.4},
            },
        ],
        bucket_type="hour",
    )
    panel = dash["panels"]["patch_strategy_effectiveness"]
    assert "strategy_success" in panel
    assert "schema_clamp" in panel["strategy_success"]
    xp = dash["panels"]["patch_strategy_xp"]
    assert "schema_clamp" in xp
    assert "alpha" in xp["schema_clamp"]
    assert "decay" in xp["schema_clamp"]
    assert "patch_strategy_xp_timeline" in dash["panels"]
