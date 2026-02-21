from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload


def test_sequence_panels_present() -> None:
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
    seq_records = [
        {
            "sequence_key": "ft:none>none>none|cause:unknown>unknown>unknown",
            "final_success": True,
            "patch_strategy": "schema_clamp",
            "sequence": [{"failure_type": "none"}],
        }
    ]
    payload = build_payload(records, sequence_records=seq_records, bucket_type="hour")
    panels = payload["panels"]
    assert "sequence_patterns" in panels
    assert "top_sequences" in panels["sequence_patterns"]
    assert panels["sequence_patterns"]["record_count"] == 1

