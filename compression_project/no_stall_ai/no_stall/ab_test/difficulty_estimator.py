"""Heuristic semantic difficulty estimator for API routing experiments."""

from __future__ import annotations

import re
from typing import Any, Dict


_COMPLEXITY_MARKERS = [
    "比較",
    "分析",
    "設計",
    "証明",
    "最適化",
    "複雑",
    "multi-step",
    "architecture",
    "tradeoff",
]


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def estimate_semantic_difficulty(text: str) -> Dict[str, Any]:
    """Estimate semantic difficulty in [0, 1] using lightweight heuristics."""
    text = (text or "").strip()
    if not text:
        return {
            "semantic_difficulty": 0.0,
            "features": {
                "char_len": 0,
                "token_len": 0,
                "complexity_marker_count": 0,
                "question_count": 0,
                "logic_connector_count": 0,
            },
        }

    char_len = len(text)
    tokens = re.findall(r"\w+", text, flags=re.UNICODE)
    token_len = len(tokens)
    question_count = text.count("?") + text.count("？")
    logic_connector_count = sum(text.count(k) for k in ["if", "then", "なら", "かつ", "または", "and", "or"])
    complexity_marker_count = sum(1 for marker in _COMPLEXITY_MARKERS if marker in text.lower())

    length_factor = _clamp(char_len / 500.0)
    token_factor = _clamp(token_len / 120.0)
    marker_factor = _clamp(complexity_marker_count / 4.0)
    question_factor = _clamp(question_count / 4.0)
    logic_factor = _clamp(logic_connector_count / 6.0)

    score = (
        (length_factor * 0.25)
        + (token_factor * 0.25)
        + (marker_factor * 0.25)
        + (question_factor * 0.10)
        + (logic_factor * 0.15)
    )

    return {
        "semantic_difficulty": _clamp(score),
        "features": {
            "char_len": char_len,
            "token_len": token_len,
            "complexity_marker_count": complexity_marker_count,
            "question_count": question_count,
            "logic_connector_count": logic_connector_count,
        },
    }
