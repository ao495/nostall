from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload


def test_interaction_gamma_hyper_dashboard_payload(tmp_path: Path) -> None:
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
            "gamma_alpha_mode_used": 0.08,
            "gamma_decay_mode_used": 0.03,
            "gamma_alpha_cause_used": 0.09,
            "gamma_decay_cause_used": 0.04,
            "timestamp": "2026-02-14T10:00:00+00:00",
            "metrics": {"sigma_after": 0.9},
        }
    ]
    hyper_path = tmp_path / "interaction_gamma_hyper_xp.json"
    hyper_path.write_text(
        '{"mode":{"research_opt":{"alpha":0.08,"decay":0.03,"xp_alpha":0.1,"xp_decay":0.0,"count":2}},'
        '"cause":{"sigma_drop":{"alpha":0.09,"decay":0.04,"xp_alpha":0.1,"xp_decay":0.0,"count":2}}}',
        encoding="utf-8",
    )
    payload = build_payload(records, interaction_gamma_hyper_path=hyper_path, bucket_type="hour")
    panels = payload["panels"]
    assert "interaction_gamma_hyper_by_mode" in panels
    assert "interaction_gamma_hyper_by_cause" in panels
    assert "interaction_gamma_hyper_timeline" in panels
