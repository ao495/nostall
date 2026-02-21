from __future__ import annotations

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import _build_causal_lag_correlations


def test_causal_lag_correlations_returns_keys() -> None:
    history = []
    for i in range(1, 8):
        history.append(
            {
                "date": f"2026-02-{i:02d}",
                "evolution_causal_score_latest": float(i) / 10.0,
                "evolution_causal_delta_rate": float(i) / 100.0,
                "evolution_reasoning_stability_latest": float(i) / 10.0,
                "decision_trace_drift_sensor": 1.0 - float(i) / 10.0,
                "evolution_rule_update_rate": 0.2 + float(i) / 20.0,
            }
        )

    out = _build_causal_lag_correlations(history)
    assert "score_to_stability_lag1" in out
    assert "delta_to_drift_lag1" in out
    assert "stability_to_rate_lag1" in out
    assert -1.0 <= float(out["score_to_stability_lag1"]) <= 1.0
    assert -1.0 <= float(out["delta_to_drift_lag1"]) <= 1.0
    assert -1.0 <= float(out["stability_to_rate_lag1"]) <= 1.0
