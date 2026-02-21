from __future__ import annotations

from no_stall_ai.no_stall.codegen.beta_seq_hyper_meta import save_beta_seq_hyper_meta
from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload


def test_beta_seq_hyper_dashboard_panels(tmp_path) -> None:
    hyper_path = tmp_path / "beta_hyper.json"
    save_beta_seq_hyper_meta(
        {
            "mode": {"research_opt": {"alpha": 0.05, "decay": 0.02, "xp_alpha": 0.1, "xp_decay": -0.1, "count": 4}},
            "cause": {"sigma_drop": {"alpha": 0.04, "decay": 0.03, "xp_alpha": 0.2, "xp_decay": -0.05, "count": 6}},
        },
        path=hyper_path,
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
                "timestamp": "2026-02-14T10:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        ],
        beta_hyper_path=hyper_path,
    )
    panels = payload["panels"]
    assert "beta_seq_hyper_by_mode" in panels
    assert "beta_seq_hyper_by_cause" in panels
    assert "research_opt" in panels["beta_seq_hyper_by_mode"]
    assert "beta_seq_meta_vs_success_corr" in panels["correlations"]

