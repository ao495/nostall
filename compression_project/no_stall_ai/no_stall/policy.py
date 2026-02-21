"""Policies that decide when to switch reasoning routes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Tuple


@dataclass(slots=True)
class SwitchPolicy:
    """Decide when to branch based on score and loop detection."""

    score_floor: float = 0.6
    default_route: str = "base"
    fallback_routes: Tuple[str, ...] = ("clarify", "summarize", "invert")

    def choose(self, score: float, looped: bool) -> str:
        if not looped and score >= self.score_floor:
            return self.default_route
        for route in self.fallback_routes:
            if route != self.default_route:
                return route
        return self.default_route
