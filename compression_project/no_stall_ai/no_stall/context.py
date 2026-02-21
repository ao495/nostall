"""Shared context structures for no_stall evaluation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Mapping, MutableMapping, Optional


@dataclass(slots=True)
class EvaluationState:
    """Represents the current state of an AI turn."""

    prompt: str
    response: str
    history: List[str] = field(default_factory=list)
    metadata: Mapping[str, Any] | None = None
    report_interval: int = 0
    steps: int = 0


@dataclass(slots=True)
class EvaluationRecord:
    """Serializable result returned by the router and written to logs."""

    response: str
    score: float
    route: str
    metrics: MutableMapping[str, float]
    looping: bool
    prompt: str
    branch_prompt: str | None = None
    metadata: Mapping[str, Any] | None = None


def as_dict(record: EvaluationRecord) -> MutableMapping[str, Any]:
    """Return a JSON-serialisable dictionary version of the record."""

    payload: MutableMapping[str, Any] = {
        "prompt": record.prompt,
        "response": record.response,
        "score": record.score,
        "route": record.route,
        "looping": record.looping,
        "metrics": dict(record.metrics),
    }
    if record.branch_prompt is not None:
        payload["branch_prompt"] = record.branch_prompt
    if record.metadata:
        payload["metadata"] = dict(record.metadata)
    return payload


# --- Token usage monitoring -------------------------------------------------

@dataclass(slots=True)
class ContextMonitor:
    """Track approximate token usage against a simple budget."""

    max_tokens: int = 16384
    current_tokens: int = 0

    def __post_init__(self) -> None:
        if self.max_tokens <= 0:
            raise ValueError("max_tokens must be positive")

    def track(self, input_text: str) -> float:
        """Tracks the number of tokens and returns the current usage ratio."""
        self.current_tokens += len(input_text) / 4
        return self.current_tokens / self.max_tokens

    @property
    def usage_ratio(self) -> float:
        return min(1.0, self.current_tokens / self.max_tokens)

    def reset(self) -> None:
        """Resets the internal token counter."""
        self.current_tokens = 0
