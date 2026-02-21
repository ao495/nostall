from __future__ import annotations

from typing import Any, Dict, List, Tuple


def _token_set(structured: Dict[str, Any]) -> set[str]:
    tokens: set[str] = set()
    for key, value in structured.items():
        tokens.add(str(key))
        if isinstance(value, dict):
            for k2, v2 in value.items():
                tokens.add(str(k2))
                tokens.add(str(v2))
        elif isinstance(value, list):
            for item in value:
                tokens.add(str(item))
        else:
            tokens.add(str(value))
    return tokens


def compute_drift_signal(current_structured: Dict[str, Any], context: Dict[str, Any]) -> Tuple[float, List[str]]:
    """
    STEP 5: 前回との構造差分から簡易ドリフトを推定する。
    """
    previous = context.get("previous_structured", {})
    if not isinstance(previous, dict) or not previous:
        return 0.1, ["previous_structured=none drift=0.10(default)"]

    current_tokens = _token_set(current_structured)
    previous_tokens = _token_set(previous)
    union = current_tokens | previous_tokens
    if not union:
        return 0.0, ["token_union=empty drift=0.00"]

    overlap = len(current_tokens & previous_tokens) / len(union)
    drift = max(0.0, min(1.0, 1.0 - overlap))
    trace = [f"token_overlap={overlap:.2f}", f"drift={drift:.2f}"]
    return drift, trace

