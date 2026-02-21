from __future__ import annotations


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def classify_xp_regime(
    global_stability: float | int | None,
    drift: float | int | None,
    volatility: float | int | None,
    xp_stability_index: float | int | None,
    forecast_stability: float | int | None = None,
) -> dict[str, float | str]:
    """Classify XP learning regime and return scaling factors.

    Regime A: Fast adaptation
    Regime B: Stable exploitation
    Regime C: Exploration
    """
    gs = _clamp(float(global_stability or 0.0), 0.0, 1.0)
    dr = abs(float(drift or 0.0))
    vol = _clamp(float(volatility or 0.0), 0.0, 1.0)
    xs = _clamp(float(xp_stability_index or 0.0), 0.0, 1.0)
    fs = _clamp(float(forecast_stability or 0.0), 0.0, 1.0)
    forecast_uncertainty = 1.0 - fs

    # A: unstable and shifting quickly
    if dr > 0.35 or (vol > 0.25 and xs < 0.50):
        return {
            "regime": "A",
            "alpha_factor": 1.25,
            "decay_factor": 0.92,
            "boost_factor": 1.12,
        }

    # B: stable exploitation
    if gs > 0.65 and dr < 0.20 and xs > 0.60:
        return {
            "regime": "B",
            "alpha_factor": 0.90,
            "decay_factor": 1.06,
            "boost_factor": 0.90,
        }

    # C: exploration under uncertainty
    if forecast_uncertainty > 0.35 or vol > 0.20:
        return {
            "regime": "C",
            "alpha_factor": 1.12,
            "decay_factor": 1.00,
            "boost_factor": 1.18,
        }

    # default conservative-middle
    return {
        "regime": "C",
        "alpha_factor": 1.05,
        "decay_factor": 1.00,
        "boost_factor": 1.05,
    }

