from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload


def test_interaction_gamma_reward_dashboard_payload(tmp_path: Path) -> None:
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
            "gamma_reward_success_used": 0.6,
            "gamma_reward_failure_used": -0.4,
            "gamma_reward_drift_used": 0.3,
            "gamma_reward_violation_used": -0.2,
            "timestamp": "2026-02-14T10:00:00+00:00",
            "metrics": {"sigma_after": 0.9},
        }
    ]
    reward_path = tmp_path / "interaction_gamma_reward_meta.json"
    reward_path.write_text(
        '{"mode":{"research_opt":{"reward_gain_success":0.6,"reward_gain_failure":-0.4,"reward_gain_drift":0.3,"reward_gain_violation":-0.2,"count":2}},'
        '"cause":{"sigma_drop":{"reward_gain_success":0.5,"reward_gain_failure":-0.3,"reward_gain_drift":0.2,"reward_gain_violation":-0.1,"count":2}}}',
        encoding="utf-8",
    )
    payload = build_payload(records, interaction_gamma_reward_meta_path=reward_path, bucket_type="hour")
    panels = payload["panels"]
    assert "interaction_gamma_reward_by_mode" in panels
    assert "interaction_gamma_reward_by_cause" in panels
    assert "interaction_gamma_reward_timeline" in panels
