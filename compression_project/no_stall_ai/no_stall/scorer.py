"""Scoring helpers for estimating stall progress."""

from __future__ import annotations

from typing import Mapping

from .metrics import entropy_like, length_delta, lexical_diversity


class StateScorer:
    """Estimate progress with lexical diversity, entropy, and length change."""

    def __init__(
        self,
        *,
        weight_diversity: float = 0.34,
        weight_entropy: float = 0.33,
        weight_length: float = 0.33,
    ) -> None:
        total = weight_diversity + weight_entropy + weight_length
        if total <= 0:
            raise ValueError("Weights must sum to > 0")
        self.weight_diversity = weight_diversity / total
        self.weight_entropy = weight_entropy / total
        self.weight_length = weight_length / total
        self._previous_text: str | None = None
        self._last_metrics: dict[str, float] = {}

    def reset(self) -> None:
        self._previous_text = None
        self._last_metrics = {}

    def score(self, text: str) -> float:
        diversity = lexical_diversity(text)
        entropy = entropy_like(text)
        if self._previous_text is None:
            delta = 0.0
            delta_component = 1.0
        else:
            delta = length_delta(self._previous_text, text)
            delta_component = min(delta, 1.0)
        self._previous_text = text

        progress = (
            self.weight_diversity * diversity
            + self.weight_entropy * entropy
            + self.weight_length * delta_component
        )
        progress = max(0.0, min(1.0, progress))
        self._last_metrics = {
            "lexical_diversity": diversity,
            "entropy_like": entropy,
            "length_delta": delta,
        }
        return progress

    @property
    def last_metrics(self) -> Mapping[str, float]:
        return self._last_metrics
