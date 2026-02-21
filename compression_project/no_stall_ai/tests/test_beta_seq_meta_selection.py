from __future__ import annotations

from no_stall_ai.no_stall.codegen.beta_seq_meta import save_beta_seq_meta
from no_stall_ai.no_stall.codegen.sequence_prior_weight import dynamic_lambda_seq


def test_beta_seq_meta_affects_dynamic_lambda(tmp_path) -> None:
    seq_state = tmp_path / "seq_state.json"
    beta_xp = tmp_path / "beta_xp.json"
    beta_meta = tmp_path / "beta_meta.json"
    seq_state.write_text(
        '{"recent":[{"drift":0.01}],"pattern_strategy_stats":{"k":{"s":{"success":8,"count":10}}}}',
        encoding="utf-8",
    )
    save_beta_seq_meta(
        {
            "mode": {"creative_opt": {"base_beta": 0.18, "beta_gain": 0.28}},
            "cause": {"sigma_drop": {"base_beta": 0.18, "beta_gain": 0.28}},
        },
        path=beta_meta,
    )
    hi, hi_meta = dynamic_lambda_seq(
        strategy_mode="creative_opt",
        router_dominant_cause="sigma_drop",
        state_path=seq_state,
        beta_xp_path=beta_xp,
        beta_meta_path=beta_meta,
    )
    save_beta_seq_meta(
        {
            "mode": {"robust_opt": {"base_beta": 0.02, "beta_gain": 0.06}},
            "cause": {"law_reject": {"base_beta": 0.02, "beta_gain": 0.06}},
        },
        path=beta_meta,
    )
    lo, lo_meta = dynamic_lambda_seq(
        strategy_mode="robust_opt",
        router_dominant_cause="law_reject",
        state_path=seq_state,
        beta_xp_path=beta_xp,
        beta_meta_path=beta_meta,
    )
    assert hi > lo
    assert hi_meta["base_beta_mode_used"] >= lo_meta["base_beta_mode_used"]
    assert hi_meta["beta_gain_mode_used"] >= lo_meta["beta_gain_mode_used"]

