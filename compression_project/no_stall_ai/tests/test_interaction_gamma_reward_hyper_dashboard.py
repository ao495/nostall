from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload


def test_interaction_gamma_reward_hyper_dashboard_payload(tmp_path: Path) -> None:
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
            "reward_alpha_success_used": 0.08,
            "reward_decay_success_used": 0.03,
            "reward_alpha_failure_used": 0.07,
            "reward_decay_failure_used": 0.02,
            "reward_alpha_drift_used": 0.06,
            "reward_decay_drift_used": 0.03,
            "reward_alpha_violation_used": 0.05,
            "reward_decay_violation_used": 0.02,
            "timestamp": "2026-02-14T10:00:00+00:00",
            "metrics": {"sigma_after": 0.9},
        }
    ]
    hyper_path = tmp_path / "interaction_gamma_reward_hyper.json"
    hyper_path.write_text(
        '{"mode":{"research_opt":{"alpha_success":0.08,"decay_success":0.03,"alpha_failure":0.07,"decay_failure":0.02,"alpha_drift":0.06,"decay_drift":0.03,"alpha_violation":0.05,"decay_violation":0.02,"count":2}},'
        '"cause":{"sigma_drop":{"alpha_success":0.08,"decay_success":0.03,"alpha_failure":0.07,"decay_failure":0.02,"alpha_drift":0.06,"decay_drift":0.03,"alpha_violation":0.05,"decay_violation":0.02,"count":2}}}',
        encoding="utf-8",
    )
    payload = build_payload(records, interaction_gamma_reward_hyper_path=hyper_path, bucket_type="hour")
    panels = payload["panels"]
    assert "interaction_gamma_reward_hyper_by_mode" in panels
    assert "interaction_gamma_reward_hyper_by_cause" in panels
    assert "interaction_gamma_reward_hyper_timeline" in panels
