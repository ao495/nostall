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


def _choose(std_res: dict, ext_res: dict) -> dict:
    std_success = bool(std_res.get("success", False))
    ext_success = bool(ext_res.get("success", False))
    if std_success and not ext_success:
        return std_res
    if ext_success and not std_success:
        return ext_res
    if _rate(ext_res) < _rate(std_res):
        return ext_res
    return std_res


def run_hybrid(text: str) -> dict:
    """Blend standard and extreme strategies, picking the better outcome."""
    category = classify_text(text)
    if category == "empty":
        return skip_response(text, "empty", extra_tags=["hybrid"])
    if category == "numeric":
        return skip_response(text, "numeric", extra_tags=["hybrid"])
    if category == "symbol":
        compacted = compact_symbols(text, limit=24)
        return ensure_gain(text, compacted, tags=["hybrid", "symbol"], min_gain=0.05)

    std_candidate = standard_transform(text)
    ext_candidate = extreme_transform(text)

    std_res = ensure_gain(text, std_candidate, tags=["hybrid", "standard"], min_gain=0.03)
    ext_res = ensure_gain(text, ext_candidate, tags=["hybrid", "extreme"], min_gain=0.06)

    return _choose(std_res, ext_res)
