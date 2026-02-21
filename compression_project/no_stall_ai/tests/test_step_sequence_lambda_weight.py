from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.sequence_prior_weight import compute_lambda_seq, dynamic_lambda_seq


def test_lambda_seq_range() -> None:
    v = compute_lambda_seq(
        strategy_mode="research_opt",
        router_dominant_cause="sigma_drop",
        sequence_success_rate=0.9,
        drift_after_avg=0.01,
    )
    assert 0.05 <= v <= 0.35


def test_lambda_seq_mode_and_cause_trend() -> None:
    a = compute_lambda_seq(
        strategy_mode="creative_opt",
        router_dominant_cause="sigma_drop",
        sequence_success_rate=0.7,
        drift_after_avg=0.02,
    )
    b = compute_lambda_seq(
        strategy_mode="robust_opt",
        router_dominant_cause="law_reject",
        sequence_success_rate=0.5,
        drift_after_avg=0.20,
    )
    assert a > b


def test_dynamic_lambda_seq_reads_state(tmp_path: Path) -> None:
    state = tmp_path / "step_sequence_state.json"
    state.write_text(
        """{
  "recent": [{"drift": 0.01}, {"drift": 0.02}],
  "pattern_strategy_stats": {
    "k1": {
      "schema_clamp": {"success": 8, "fail": 2, "count": 10}
    }
  }
}
""",
        encoding="utf-8",
    )
    lam, meta = dynamic_lambda_seq(
        strategy_mode="research_opt",
        router_dominant_cause="sigma_drop",
        state_path=state,
    )
    assert 0.05 <= lam <= 0.35
    assert meta["sequence_success_rate"] > 0.5

