"""
evaluation.py
Mini Reasoner Evaluation Score v1.0
"""
from __future__ import annotations

from typing import Any, Dict, Optional

# CORE_SCORE_v1 推奨重み
CORE_SCORE_WEIGHTS_V1: Dict[str, float] = {
    "coherence": 0.40,
    "drift_inverse": 0.25,
    "stability": 0.20,
    "reward_gain": 0.15,
}

# 成否判定閾値
SUCCESS_THRESHOLD_V1 = 0.72
RETRY_THRESHOLD_V1 = 0.55


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _to_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _pick_numeric(*values: Any) -> Optional[float]:
    for value in values:
        as_float = _to_float(value)
        if as_float is not None:
            return as_float
    return None


def extract_reasoner_scores(trace: Dict[str, Any]) -> Optional[Dict[str, float]]:
    """
    トレースからスコア成分を抽出する。
    4指標が揃わない場合は None を返す。
    """
    context = trace.get("context", {}) if isinstance(trace.get("context"), dict) else {}
    result = trace.get("result", {}) if isinstance(trace.get("result"), dict) else {}
    scores = trace.get("scores", {}) if isinstance(trace.get("scores"), dict) else {}

    coherence = _pick_numeric(
        scores.get("coherence"),
        scores.get("coherence_score"),
        context.get("coherence"),
        context.get("coherence_score"),
        result.get("coherence"),
        result.get("coherence_score"),
    )
    drift = _pick_numeric(
        scores.get("drift"),
        scores.get("drift_score"),
        context.get("drift"),
        context.get("drift_score"),
        result.get("drift"),
        result.get("drift_score"),
    )
    stability = _pick_numeric(
        scores.get("stability"),
        scores.get("stability_score"),
        context.get("stability"),
        context.get("stability_score"),
        result.get("stability"),
        result.get("stability_score"),
    )
    reward_gain = _pick_numeric(
        scores.get("reward_gain"),
        scores.get("reward_gain_score"),
        context.get("reward_gain"),
        context.get("reward_gain_score"),
        result.get("reward_gain"),
        result.get("reward_gain_score"),
    )

    if None in (coherence, drift, stability, reward_gain):
        return None

    return {
        "coherence": _clamp01(float(coherence)),
        "drift": _clamp01(float(drift)),
        "stability": _clamp01(float(stability)),
        "reward_gain": _clamp01(float(reward_gain)),
    }


def compute_core_score_v1(scores: Dict[str, float]) -> float:
    """
    CORE_SCORE_v1 を算出する。
    """
    coherence = _clamp01(float(scores.get("coherence", 0.0)))
    drift = _clamp01(float(scores.get("drift", 0.0)))
    stability = _clamp01(float(scores.get("stability", 0.0)))
    reward_gain = _clamp01(float(scores.get("reward_gain", 0.0)))

    core = (
        CORE_SCORE_WEIGHTS_V1["coherence"] * coherence
        + CORE_SCORE_WEIGHTS_V1["drift_inverse"] * (1.0 - drift)
        + CORE_SCORE_WEIGHTS_V1["stability"] * stability
        + CORE_SCORE_WEIGHTS_V1["reward_gain"] * reward_gain
    )
    return _clamp01(core)


def judge_core_score_v1(core_score: float) -> str:
    """
    CORE_SCORE_v1 の成否判定。
    """
    score = _clamp01(float(core_score))
    if score >= SUCCESS_THRESHOLD_V1:
        return "success"
    if score >= RETRY_THRESHOLD_V1:
        return "retry"
    return "failure"

