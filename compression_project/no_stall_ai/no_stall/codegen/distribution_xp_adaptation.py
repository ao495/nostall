from __future__ import annotations


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def compute_xp_alpha(
    global_stability: float | int | None,
    drift: float | int | None,
    volatility: float | int | None,
) -> float:
    """Adaptive learning rate for distribution XP.

    Higher drift/volatility -> faster adaptation.
    Higher global stability -> slower adaptation.
    """
    s = float(global_stability or 0.0)
    d = abs(float(drift or 0.0))
    v = float(volatility or 0.0)
    alpha = 0.05 + (0.25 * d) + (0.10 * v) - (0.20 * s)
    return _clamp(alpha, 0.03, 0.30)


def compute_xp_decay(
    stability: float | int | None,
    forecast_stability: float | int | None,
) -> float:
    """Adaptive decay for distribution XP.

    Stable regimes retain XP; unstable regimes forget faster.
    """
    s = float(stability or 0.0)
    fs = float(forecast_stability or 0.0)
    forecast_instability = 1.0 - fs
    decay = 0.90 + (0.05 * s) - (0.10 * forecast_instability)
    return _clamp(decay, 0.80, 0.97)


def apply_xp_adaptation(
    xp: float | int | None,
    reward: float | int | None,
    alpha: float | int | None,
    decay: float | int | None,
) -> float:
    x = float(xp or 0.0)
    r = float(reward or 0.0)
    a = float(alpha or 0.1)
    d = float(decay or 0.9)
    new_xp = (x * d) + (a * r)
    return _clamp(new_xp, -1.0, 1.0)

