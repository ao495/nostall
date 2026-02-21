from __future__ import annotations

from typing import Any, Mapping


def _f(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def _norm_signed(x: float, scale: float = 1.0) -> float:
    if scale <= 0:
        return 0.0
    v = x / scale
    return max(-1.0, min(1.0, v))


def compute_meta_policy_fingerprint(step_payload: Mapping[str, Any]) -> dict[str, Any]:
    """Build compact meta-policy fingerprint from E7 signals.

    v0.1: extraction only (no score influence).
    """
    regime = str(step_payload.get("fusion_xp_regime") or "C")
    regime_onehot = [1.0 if regime == r else 0.0 for r in ("A", "B", "C")]

    stability = _clamp01(_f(step_payload.get("fusion_global_stability")))
    drift = abs(_f(step_payload.get("fusion_stable_pattern_drift")))
    forecast_stability = _clamp01(_f(step_payload.get("fusion_forecast_stability_index")))
    temporal = _clamp01(_f(step_payload.get("fusion_stable_pattern_temporal_weight")))
    propagation_bias = _f(step_payload.get("fusion_propagation_bias"))
    mini_bias = _f(step_payload.get("fusion_mini_policy_bias_final"))
    step_bias = _f(step_payload.get("fusion_step_policy_bias_final"))
    mode_bias = _f(step_payload.get("fusion_mode_policy_bias_final"))
    xp_alpha = _f(step_payload.get("fusion_distribution_xp_alpha_regime"))
    xp_decay = _f(step_payload.get("fusion_distribution_xp_decay_regime"))
    xp_boost = _f(step_payload.get("fusion_distribution_xp_boost_regime"))
    xp_stability = _clamp01(_f(step_payload.get("fusion_xp_stability_index")))
    pattern_prior = _clamp01(_f(step_payload.get("fusion_stable_pattern_final_prior")))
    forecast_prior = _clamp01(_f(step_payload.get("fusion_stable_pattern_forecast_prior_used")))
    score_after = _f(step_payload.get("fusion_score_after_xp_regime"))

    pattern_signature = [
        _norm_signed(pattern_prior, 1.0),
        _norm_signed(forecast_prior, 1.0),
        _norm_signed(temporal, 1.0),
        _norm_signed(drift, 1.0),
        _norm_signed(forecast_stability, 1.0),
    ]
    distribution_signature = [
        _norm_signed(propagation_bias, 0.05),
        _norm_signed(mini_bias, 0.03),
        _norm_signed(step_bias, 0.03),
        _norm_signed(mode_bias, 0.02),
        _norm_signed(xp_boost, 0.05),
    ]
    stability_signature = [
        _norm_signed(stability, 1.0),
        _norm_signed(xp_stability, 1.0),
        _norm_signed(1.0 - drift, 1.0),
        _norm_signed(forecast_stability, 1.0),
        _norm_signed(temporal, 1.0),
    ]

    policy_vector = (
        regime_onehot
        + pattern_signature
        + distribution_signature
        + stability_signature
        + [
            _norm_signed(xp_alpha, 0.4),
            _norm_signed(xp_decay, 1.2),
            _norm_signed(score_after, 2.0),
        ]
    )

    return {
        "stability": stability,
        "regime": regime,
        "xp_alpha": xp_alpha,
        "xp_decay": xp_decay,
        "xp_boost": xp_boost,
        "pattern_signature": pattern_signature,
        "distribution_signature": distribution_signature,
        "stability_signature": stability_signature,
        "policy_vector": policy_vector,
    }

