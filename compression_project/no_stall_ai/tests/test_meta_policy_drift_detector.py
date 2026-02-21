from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_drift_detector import (
    classify_meta_policy_regime,
    compute_meta_policy_drift,
    compute_meta_policy_stability_score,
)


def test_meta_policy_drift_detector_basic() -> None:
    history = [
        [0.0, 0.0, 0.0],
        [0.01, 0.0, 0.0],
        [0.03, 0.0, 0.0],
        [0.06, 0.0, 0.0],
    ]
    out = compute_meta_policy_drift(history, window=10)
    assert out["avg_drift"] > 0.0
    assert out["max_drift"] >= out["avg_drift"]
    assert out["variance"] >= 0.0

    regime = classify_meta_policy_regime(out["avg_drift"], out["drift_accel"])
    assert regime in {"Stable", "Adaptive", "Unstable"}

    score = compute_meta_policy_stability_score(
        out["avg_drift"],
        out["drift_accel"],
        out["variance"],
    )
    assert 0.0 <= score <= 1.0

