"""Heuristic context redundancy estimator for API routing experiments."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any, Dict


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def estimate_context_redundancy(text: str) -> Dict[str, Any]:
    """Estimate context redundancy in [0, 1]. Higher means more repeated context."""
    text = (text or "").strip()
    if not text:
        return {
            "context_redundancy": 0.0,
            "features": {
                "token_count": 0,
                "unique_token_ratio": 0.0,
                "line_repeat_ratio": 0.0,
                "high_freq_token_ratio": 0.0,
            },
        }

    tokens = re.findall(r"\w+", text, flags=re.UNICODE)
    token_count = len(tokens)
    if token_count == 0:
        return {
            "context_redundancy": 0.0,
            "features": {
                "token_count": 0,
                "unique_token_ratio": 0.0,
                "line_repeat_ratio": 0.0,
                "high_freq_token_ratio": 0.0,
            },
        }

    token_counter = Counter(t.lower() for t in tokens)
    unique_token_ratio = len(token_counter) / token_count
    repeated_token_weight = sum(c for _, c in token_counter.items() if c >= 3) / token_count

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if lines:
        line_counter = Counter(lines)
        repeated_lines = sum(c for _, c in line_counter.items() if c >= 2)
        line_repeat_ratio = repeated_lines / len(lines)
    else:
        line_repeat_ratio = 0.0

    redundancy = (
        (1.0 - _clamp(unique_token_ratio)) * 0.45
        + _clamp(repeated_token_weight) * 0.35
        + _clamp(line_repeat_ratio) * 0.20
    )

    return {
        "context_redundancy": _clamp(redundancy),
        "features": {
            "token_count": token_count,
            "unique_token_ratio": _clamp(unique_token_ratio),
            "line_repeat_ratio": _clamp(line_repeat_ratio),
            "high_freq_token_ratio": _clamp(repeated_token_weight),
        },
    }
