from __future__ import annotations

from no_stall_ai.no_stall.codegen.beta_seq_meta import save_beta_seq_meta
from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload


def test_beta_seq_meta_dashboard_payload(tmp_path) -> None:
    meta_path = tmp_path / "beta_seq_meta.json"
    save_beta_seq_meta(
        {
            "mode": {"research_opt": {"base_beta": 0.11, "beta_gain": 0.17, "xp": 0.4, "count": 9}},
            "cause": {"sigma_drop": {"base_beta": 0.10, "beta_gain": 0.18, "xp": 0.5, "count": 12}},
        },
        path=meta_path,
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
                "beta_mode_used": 0.11,
                "beta_cause_used": 0.12,
                "lambda_seq_used": 0.2,
                "timestamp": "2026-02-14T10:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        ],
        beta_meta_path=meta_path,
    )
    panels = payload["panels"]
    assert "beta_seq_meta_by_mode" in panels
    assert "beta_seq_meta_by_cause" in panels
    assert "beta_seq_meta_vs_success_corr" in panels["correlations"]
    assert "research_opt" in panels["beta_seq_meta_by_mode"]

