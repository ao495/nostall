"""Manages historical checkpoints to detect hidden stalls."""

from __future__ import annotations

from typing import Any, Deque, Dict, List, Mapping
from collections import deque

# A more sophisticated similarity check would be needed here.
# For now, let's use a placeholder for similarity.
def _are_similar(text1: str, text2: str) -> bool:
    """Placeholder for a real similarity metric."""
    # Using a simple heuristic for now.
    from difflib import SequenceMatcher
    return SequenceMatcher(None, text1, text2).ratio() > 0.9

class CheckpointManager:
    """Manages historical checkpoints to detect hidden stalls."""

    def __init__(self, last_n: int = 3):
        if last_n < 2:
            raise ValueError("last_n must be at least 2 for stall detection")
        self.history: Deque[Dict[str, Any]] = deque(maxlen=last_n)

    def keep(self, output: str, score: float) -> None:
        """Keeps track of the last n outputs and scores."""
        self.history.append({"output": output, "score": score})

    def reset(self) -> None:
        """Clears the history of checkpoints."""
        self.history.clear()

    def detect_stall(self) -> bool:
        """
        Detects hidden stalls where output similarity is high but score is not improving.
        """
        if len(self.history) < 2:
            return False

        last_item = self.history[-1]
        prev_item = self.history[-2]

        # Check for high similarity and non-improving score
        if _are_similar(last_item["output"], prev_item["output"]) and last_item["score"] <= prev_item["score"]:
            return True
        return False

    def explain_state(self, prompt: str, ctx: Mapping[str, Any]) -> str:
        """
        Generates a self-explanation of the current state.
        This is a template to be filled.
        """
        # The actual implementation would need to extract this information
        # from the context and prompt.
        current_goal = "(not implemented)"
        what_has_been_tried = f"({len(self.history)} steps taken, last score: {self.history[-1]['score']:.2f})"
        why_no_progress = "Repetitive output without score improvement."
        next_options = "(1) Re-summarize the goal, (2) Try a completely different approach, (3) Ask for clarification."

        explanation = f"""Current goal: {current_goal}
What has been tried: {what_has_been_tried}
Why no progress: {why_no_progress}
Next options: {next_options}"""
        return explanation
