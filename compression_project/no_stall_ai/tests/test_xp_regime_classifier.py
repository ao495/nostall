from __future__ import annotations

from no_stall_ai.no_stall.codegen.xp_regime_classifier import classify_xp_regime


def test_xp_regime_classifier_outputs_expected_keys() -> None:
    res = classify_xp_regime(
        global_stability=0.8,
        drift=0.1,
        volatility=0.1,
        xp_stability_index=0.7,
        forecast_stability=0.9,
    )
    assert set(res.keys()) == {"regime", "alpha_factor", "decay_factor", "boost_factor"}
    assert res["regime"] in {"A", "B", "C"}

