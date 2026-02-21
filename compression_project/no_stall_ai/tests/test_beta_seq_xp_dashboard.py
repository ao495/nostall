from __future__ import annotations

from no_stall_ai.no_stall.codegen.beta_seq_xp import save_beta_seq_xp
from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload


def test_beta_seq_xp_dashboard_keys(tmp_path) -> None:
    beta_path = tmp_path / "beta_seq_xp.json"
    save_beta_seq_xp(
        {
            "beta_mode": {"research_opt": {"xp": 0.7, "success": 9, "fail": 2, "count": 11}},
            "beta_cause": {"sigma_drop": {"xp": 0.4, "success": 6, "fail": 3, "count": 9}},
        },
        path=beta_path,
    )
    payload = build_payload(
        [
            {
                "node": "n1",
                "mini_id": "m1",
                "strategy_mode": "research_opt",
                "router_dominant_cause": "sigma_drop",
                "success": True,
                "output_schema_ok": True,
                "safe_fallback_used": False,
                "failure_type": "none",
                "beta_mode_used": 0.12,
                "beta_cause_used": 0.11,
                "lambda_seq_used": 0.2,
                "timestamp": "2026-02-14T10:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        ],
        beta_xp_path=beta_path,
    )
    panels = payload["panels"]
    assert "beta_seq_xp_by_mode" in panels
    assert "beta_seq_xp_by_cause" in panels
    assert "beta_seq_xp_timeline" in panels
    assert "beta_seq_correlation" in panels
    assert "research_opt" in panels["beta_seq_xp_by_mode"]

