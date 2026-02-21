from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload


def test_interaction_gamma_dashboard_payload(tmp_path: Path) -> None:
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
            "gamma_mode_used": 0.12,
            "gamma_cause_used": 0.10,
            "gamma_final_used": 0.22,
            "timestamp": "2026-02-14T10:00:00+00:00",
            "metrics": {"sigma_after": 0.9},
        }
    ]
    xp_path = tmp_path / "interaction_gamma_xp.json"
    xp_path.write_text(
        '{"mode":{"research_opt":{"xp":0.1,"trials":2,"alpha":0.08,"decay":0.03}},'
        '"cause":{"sigma_drop":{"xp":0.1,"trials":2,"alpha":0.08,"decay":0.03}}}',
        encoding="utf-8",
    )
    payload = build_payload(records, interaction_gamma_xp_path=xp_path, bucket_type="hour")
    panels = payload["panels"]
    assert "interaction_gamma_by_mode" in panels
    assert "interaction_gamma_by_cause" in panels
    assert "interaction_gamma_timeline" in panels
    assert "interaction_gamma_xp_by_mode" in panels
