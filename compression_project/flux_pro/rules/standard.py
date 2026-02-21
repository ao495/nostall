from __future__ import annotations

from .utils import (
    classify_text,
    compact_symbols,
    ensure_gain,
    skip_response,
    standard_transform,
)


def run_standard(text: str) -> dict:
    """Apply conservative shortening while keeping numeric fidelity."""
    category = classify_text(text)
    if category == "empty":
        return skip_response(text, "empty", extra_tags=["standard"])
    if category == "numeric":
        return skip_response(text, "numeric", extra_tags=["standard"])
    if category == "symbol":
        compacted = compact_symbols(text, limit=28)
        return ensure_gain(text, compacted, tags=["standard", "symbol"], min_gain=0.02)
    candidate = standard_transform(text)
    min_gain = 0.01 if category == "short" else 0.03
    return ensure_gain(text, candidate, tags=["standard"], min_gain=min_gain)
