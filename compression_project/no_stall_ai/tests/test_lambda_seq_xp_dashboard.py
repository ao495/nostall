from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_step_learning_dashboard import build_payload
from no_stall_ai.no_stall.codegen.lambda_seq_xp import save_lambda_seq_xp


def test_lambda_seq_xp_panels_exist(tmp_path: Path) -> None:
    lambda_path = tmp_path / "lambda_seq_xp.json"
    save_lambda_seq_xp(
        {
            "by_mode": {"research_opt": {"xp": 0.8, "success": 10, "fail": 3, "count": 13}},
            "by_cause": {"sigma_drop": {"xp": 0.5, "success": 7, "fail": 4, "count": 11}},
        },
        path=lambda_path,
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
                "lambda_seq_used": 0.22,
                "timestamp": "2026-02-14T10:00:00+00:00",
                "metrics": {"sigma_after": 0.9},
            }
        ],
        lambda_xp_path=lambda_path,
    )
    panels = payload["panels"]
    assert "lambda_seq_xp_by_mode" in panels
    assert "lambda_seq_xp_by_cause" in panels
    assert "lambda_seq_xp_timeline" in panels
    assert "lambda_seq_xp_vs_success_corr" in panels["correlations"]
    assert "research_opt" in panels["lambda_seq_xp_by_mode"]
