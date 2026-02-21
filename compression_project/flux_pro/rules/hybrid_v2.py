from __future__ import annotations
from typing import List

from .utils import (
    classify_text,
    skip_response,
    ensure_gain,
    standard_transform,
    extreme_lite1_transform,
    extreme_lite2_transform,
    get_digits_ratio,
    get_symbols_ratio,
    _has_unbalanced_pairs,
)

def _choose_best(results: List[dict]) -> dict:
    """Choose the best result, prioritizing actual compressions."""
    # Filter for results that actually compressed the text
    valid_compressions = [r for r in results if r.get("rate", 1.0) < 1.0]

    if valid_compressions:
        # If there are actual compressions, find the best one among them
        return min(valid_compressions, key=lambda r: r.get("rate", 1.0))
    else:
        # If no compression was achieved, return the first result (which will be a "skip")
        # The CLI's _force_recovery will then ensure the original text is used.
        return results[0]

def run_hybrid_v2(text: str) -> dict:
    """Run the v2 hybrid compression strategy, selecting the best of three transforms."""
    category = classify_text(text)
    if category in ("empty", "numeric", "symbol"):
        return skip_response(text, category, extra_tags=["hybrid_v2"])

    # --- Compression Layer ---
    transforms = {
        "extreme_lite1": (extreme_lite1_transform, 0.05),
        "extreme_lite2": (extreme_lite2_transform, 0.03),
        "standard": (standard_transform, 0.01),
    }

    results = []
    for name, (transform_func, min_gain) in transforms.items():
        candidate_text = transform_func(text)
        result = ensure_gain(text, candidate_text, tags=["hybrid_v2", name], min_gain=min_gain)
        results.append(result)

    # Select the best result using the new choosing logic
    best_result = _choose_best(results)

    # --- AI Correction Layer ---
    final_candidate = best_result.get("compressed", text)
    rate = best_result.get("rate", 1.0)

    needs_attention = False
    attention_reasons = []

    if get_digits_ratio(text) > 0.65:
        needs_attention = True
        attention_reasons.append("high_digits_ratio")
    
    if get_symbols_ratio(text) > 0.65:
        needs_attention = True
        attention_reasons.append("high_symbols_ratio")

    if _has_unbalanced_pairs(text, final_candidate):
        needs_attention = True
        attention_reasons.append("unbalanced_brackets")

    if rate < 0.30:
        needs_attention = True
        attention_reasons.append("low_rate")

    if needs_attention:
        # Use set to avoid duplicate tags
        tags = set(best_result.get("tags", []))
        tags.add("attention_ai")
        tags.update(attention_reasons)
        best_result["tags"] = sorted(list(tags))

    return best_result