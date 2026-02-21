"""Detectors responsible for flagging potential AI loops."""

from __future__ import annotations

from collections import deque
from typing import Deque, Iterable, List, Optional, Mapping

from .metrics import self_similarity


class LoopDetector:
    """Detect repeated responses based on similarity thresholds."""

    def __init__(
        self,
        *,
        similarity_threshold: float = 0.85,
        max_repeats: int = 2,
        window: int = 5,
    ) -> None:
        if not 0 <= similarity_threshold <= 1:
            raise ValueError("similarity_threshold must be between 0 and 1")
        if max_repeats < 1:
            raise ValueError("max_repeats must be >= 1")
        if window < 1:
            raise ValueError("window must be >= 1")
        self.similarity_threshold = float(similarity_threshold)
        self.max_repeats = int(max_repeats)
        self.window = int(window)
        self._history: Deque[str] = deque(maxlen=window)
        self._repeat_count = 0

    @property
    def history(self) -> Iterable[str]:
        return tuple(self._history)

    def reset(self) -> None:
        self._history.clear()
        self._repeat_count = 0

    def register(self, response: str) -> bool:
        """Register a response and return True when a loop is detected."""

        history_for_similarity: List[str] = []
        if self._history:
            history_for_similarity.append(self._history[-1])
        similarity = self_similarity(response, history_for_similarity)
        if similarity >= self.similarity_threshold:
            self._repeat_count += 1
        else:
            self._repeat_count = 0
        self._history.append(response)
        return self.is_looping

    def detect(self, prompt: str, metadata: Optional[Mapping[str, object]] = None) -> bool:
        """
        Detect loop based on prompt and metadata.
        This is a compatibility method that uses the current state.
        For actual loop detection, use register() after getting the response.
        
        Args:
            prompt: The prompt text
            metadata: Optional metadata dictionary
            
        Returns:
            True if a loop is detected, False otherwise
        """
        # For compatibility, return current looping state
        # Actual detection should be done via register() after response is generated
        return self.is_looping

    @property
    def repeat_count(self) -> int:
        return self._repeat_count

    @property
    def is_looping(self) -> bool:
        return self._repeat_count >= self.max_repeats
