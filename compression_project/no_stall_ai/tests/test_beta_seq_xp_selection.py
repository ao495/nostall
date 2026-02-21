from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.beta_seq_xp import update_beta_seq_xp
from no_stall_ai.no_stall.codegen.sequence_prior_weight import dynamic_lambda_seq


def test_beta_seq_xp_modulates_lambda(tmp_path: Path) -> None:
    seq_state = tmp_path / "step_sequence_state.json"
    seq_state.write_text(
        '{"recent":[{"drift":0.01}],"pattern_strategy_stats":{"k":{"s":{"success":8,"count":10}}}}',
        encoding="utf-8",
    )
    beta_path = tmp_path / "beta_seq_xp.json"

    for _ in range(40):
        update_beta_seq_xp(mode="creative_opt", cause="sigma_drop", success=True, path=beta_path)
    lam_hi, meta_hi = dynamic_lambda_seq(
        strategy_mode="creative_opt",
        router_dominant_cause="sigma_drop",
        state_path=seq_state,
        beta_xp_path=beta_path,
    )

    for _ in range(40):
        update_beta_seq_xp(mode="robust_opt", cause="law_reject", success=False, path=beta_path)
    lam_lo, meta_lo = dynamic_lambda_seq(
        strategy_mode="robust_opt",
        router_dominant_cause="law_reject",
        state_path=seq_state,
        beta_xp_path=beta_path,
    )

    assert 0.05 <= lam_hi <= 0.35
    assert 0.05 <= lam_lo <= 0.35
    assert lam_hi > lam_lo
    assert "beta_mode_final" in meta_hi
    assert "beta_cause_final" in meta_lo

