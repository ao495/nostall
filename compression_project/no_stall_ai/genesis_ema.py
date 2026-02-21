from __future__ import annotations
from typing import Any, Dict


def _f(x, d=0.0) -> float:
    try:
        return float(x)
    except Exception:
        return float(d)


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def outcome_to_reward(outcome: Dict[str, Any]) -> float:
    """
    Map KPI signals onto a [0, 1] reward.
    """
    if "success" in outcome:
        return 1.0 if bool(outcome["success"]) else 0.0

    if "health" in outcome:
        h = _clamp(_f(outcome["health"], 0.0), 0.0, 100.0)
        r = h / 100.0

        mode = str(outcome.get("mode", "RESEARCH")).upper()
        if mode == "SAFE":
            return r

        p = 1.6 if mode == "RESEARCH" else 1.8
        floor = 0.0
        if "neg_p" in outcome:
            p = float(outcome["neg_p"])
        if "neg_floor" in outcome:
            floor = float(outcome["neg_floor"])

        return _clamp(r ** p, floor, 1.0)

    return 0.5


def error_to_penalty(pred_error: Any) -> float:
    if pred_error is None:
        return 1.0
    e = _clamp(_f(pred_error, 0.0), 0.0, 2.0)
    return _clamp(1.0 - 0.25 * e, 0.5, 1.0)


def update_seed_ema(seed: Dict[str, Any], outcome: Dict[str, Any], alpha: float = 0.12) -> Dict[str, Any]:
    ema = _clamp(_f(seed.get("ema_score", 0.5), 0.5), 0.0, 1.0)
    n = int(seed.get("ema_n", 0) or 0)

    reward = outcome_to_reward(outcome)
    pred_err = outcome.get("pred_error")
    reward *= error_to_penalty(pred_err)
    reward = _clamp(reward, 0.0, 1.0)

    ema2 = (1.0 - alpha) * ema + alpha * reward
    seed["ema_score"] = float(_clamp(ema2, 0.0, 1.0))
    seed["ema_n"] = n + 1
    seed["last_reward"] = float(reward)
    return seed
