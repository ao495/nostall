from __future__ import annotations

from no_stall_ai.no_stall.codegen.beta_seq_hyper_meta import save_beta_seq_hyper_meta
from no_stall_ai.no_stall.codegen.sequence_prior_weight import dynamic_lambda_seq


def test_dynamic_lambda_exposes_hyper_params(tmp_path) -> None:
    seq_state = tmp_path / "seq_state.json"
    beta_xp_path = tmp_path / "beta_xp.json"
    beta_meta_path = tmp_path / "beta_meta.json"
    hyper_path = tmp_path / "beta_hyper.json"
    seq_state.write_text(
        '{"recent":[{"drift":0.01}],"pattern_strategy_stats":{"k":{"s":{"success":8,"count":10}}}}',
        encoding="utf-8",
    )
    save_beta_seq_hyper_meta(
        {
            "mode": {"research_opt": {"alpha": 0.08, "decay": 0.03}},
            "cause": {"sigma_drop": {"alpha": 0.07, "decay": 0.02}},
        },
        path=hyper_path,
    )
    lam, meta = dynamic_lambda_seq(
        strategy_mode="research_opt",
        router_dominant_cause="sigma_drop",
        state_path=seq_state,
        beta_xp_path=beta_xp_path,
        beta_meta_path=beta_meta_path,
        beta_hyper_path=hyper_path,
    )
    assert 0.05 <= lam <= 0.35
    assert meta["alpha_mode_used"] == 0.08
    assert meta["decay_mode_used"] == 0.03
    assert meta["alpha_cause_used"] == 0.07
    assert meta["decay_cause_used"] == 0.02

