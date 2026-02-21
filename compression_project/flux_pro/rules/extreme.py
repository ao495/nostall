from __future__ import annotations

from .utils import (
    classify_text,
    compact_symbols,
    ensure_gain,
    extreme_transform,
    skip_response,
)


def run_extreme(text: str) -> dict:
    """Aggressive shortening that keeps numeric tokens intact."""
    category = classify_text(text)
    if category == "empty":
        return skip_response(text, "empty", extra_tags=["extreme"])
    if category == "numeric":
        return skip_response(text, "numeric", extra_tags=["extreme"])
    if category == "symbol":
        compacted = compact_symbols(text, limit=20)
        return ensure_gain(text, compacted, tags=["extreme", "symbol"], min_gain=0.08)
    candidate = extreme_transform(text)
    if category in {"short", "medium"}:
        min_gain = 0.05
    elif category in {"long", "very_long"}:
        min_gain = 0.12
    else:
        min_gain = 0.07
    return ensure_gain(text, candidate, tags=["extreme"], min_gain=min_gain)
