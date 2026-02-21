from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload


def test_interaction_panel_present() -> None:
    records = [
        {
            "node": "n1",
            "mini_id": "m1",
            "strategy_mode": "research_opt",
            "success": True,
            "output_schema_ok": True,
            "safe_fallback_used": False,
            "failure_type": "none",
            "patch_strategy": "schema_clamp",
            "timestamp": "2026-02-14T10:00:00+00:00",
            "metrics": {"sigma_after": 0.9},
        }
    ]
    interaction_records = [
        {
            "edges": ["cause:sigma_drop->sigma_drop", "strategy:schema_clamp->schema_clamp"],
            "patch_strategy": "schema_clamp",
            "success": True,
        }
    ]
    payload = build_payload(records, interaction_records=interaction_records, bucket_type="hour")
    panels = payload["panels"]
    assert "interaction_patterns" in panels
    assert panels["interaction_patterns"]["record_count"] == 1
    assert panels["interaction_patterns"]["top_edges"]
