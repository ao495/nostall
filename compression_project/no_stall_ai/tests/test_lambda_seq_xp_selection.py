from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.lambda_seq_xp import update_lambda_seq_xp
from no_stall_ai.no_stall.codegen.sequence_prior_weight import dynamic_lambda_seq


def test_lambda_seq_is_adjusted_by_xp(tmp_path: Path) -> None:
    seq_state = tmp_path / "step_sequence_state.json"
    seq_state.write_text(
        '{"recent": [{"drift": 0.02}], "pattern_strategy_stats": {"k": {"s": {"success": 6, "count": 10}}}}',
        encoding="utf-8",
    )
    xp_path = tmp_path / "lambda_seq_xp.json"

    # positive experience
    for _ in range(30):
        update_lambda_seq_xp(mode="research_opt", cause="sigma_drop", success=True, path=xp_path)
    lam_good, meta_good = dynamic_lambda_seq(
        strategy_mode="research_opt",
        router_dominant_cause="sigma_drop",
        state_path=seq_state,
        lambda_xp_path=xp_path,
    )

    # negative experience
    for _ in range(30):
        update_lambda_seq_xp(mode="robust_opt", cause="law_reject", success=False, path=xp_path)
    lam_bad, meta_bad = dynamic_lambda_seq(
        strategy_mode="robust_opt",
        router_dominant_cause="law_reject",
        state_path=seq_state,
        lambda_xp_path=xp_path,
    )
    assert 0.05 <= lam_good <= 0.35
    assert 0.05 <= lam_bad <= 0.35
    assert lam_good > lam_bad
    assert "lambda_seq_mode_adjust" in meta_good
    assert "lambda_seq_cause_adjust" in meta_bad

