from __future__ import annotations

from .utils import (
    classify_text,
    compact_symbols,
    ensure_gain,
    extreme_transform,
    skip_response,
    standard_transform,
)


def _rate(res: dict) -> float:
    try:
        return float(res.get("rate", 1.0) or 1.0)
    except (TypeError, ValueError):
        return 1.0


def run_auto(text: str) -> dict:
    """Select a strategy dynamically based on the input profile."""
    category = classify_text(text)
    if category == "empty":
        return skip_response(text, "empty", extra_tags=["auto"])
    if category == "numeric":
        return skip_response(text, "numeric", extra_tags=["auto"])
    if category == "symbol":
        compacted = compact_symbols(text, limit=22)
        return ensure_gain(text, compacted, tags=["auto", "symbol"], min_gain=0.05)

    if category == "short":
        candidate = standard_transform(text)
        return ensure_gain(text, candidate, tags=["auto", "standard"], min_gain=0.0)

    if category in {"long", "very_long"}:
        extreme_res = ensure_gain(text, extreme_transform(text), tags=["auto", "extreme"], min_gain=0.05)
        if (not extreme_res.get("success", False)) or ("skip" in extreme_res.get("tags", [])):
            standard_res = ensure_gain(text, standard_transform(text), tags=["auto", "standard"], min_gain=0.02)
            if _rate(standard_res) <= _rate(extreme_res):
                return standard_res
        return extreme_res

    standard_res = ensure_gain(text, standard_transform(text), tags=["auto", "standard"], min_gain=0.02)
    extreme_res = ensure_gain(text, extreme_transform(text), tags=["auto", "extreme"], min_gain=0.05)

    if extreme_res.get("success", False) and (
        _rate(extreme_res) < _rate(standard_res) or not standard_res.get("success", False)
    ):
        return extreme_res
    return standard_res
