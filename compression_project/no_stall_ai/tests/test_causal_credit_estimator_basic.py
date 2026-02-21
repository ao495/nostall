from __future__ import annotations

from no_stall_ai.no_stall.scheduler.causal_credit_estimator import estimate_causal_credit


def _entry(stability: float, drift: float, spike: float, external: float = 0.0) -> dict:
    return {
        "credit": {
            "stability": stability,
            "drift": drift,
            "spike": spike,
            "external": external,
        }
    }


def test_estimator_positive_score_and_delta() -> None:
    rows = [_entry(0.20, -0.05, -0.02) for _ in range(30)]
    out = estimate_causal_credit(rows)

    assert out["applied"] is True
    assert out["sample_size"] == 30
    assert float(out["score"]) > 0.0
    assert float(out["delta_rule_update_rate"]) > 0.0
    assert 0.2 <= float(out["confidence"]) <= 1.0


def test_estimator_insufficient_samples_returns_zero_delta() -> None:
    rows = [_entry(0.30, -0.01, -0.01) for _ in range(3)]
    out = estimate_causal_credit(rows)

    assert out["applied"] is False
    assert out["reason"] == "insufficient_samples"
    assert float(out["delta_rule_update_rate"]) == 0.0
