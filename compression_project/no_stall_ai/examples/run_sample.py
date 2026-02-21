"""Example demonstrating NoStallRouter with a dummy AI."""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List

# Ensure the project root is importable when running as a script.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from no_stall.context import ContextMonitor, EvaluationRecord
from no_stall.checkpoints import CheckpointManager
from no_stall.detectors import LoopDetector
from no_stall.logger import StateLogger
from no_stall.router import NoStallRouter
from no_stall.scorer import StateScorer
from no_stall.policy import SwitchPolicy


@dataclass
class DummyAI:
    """Simple AI stub cycling through canned outputs."""

    outputs: Iterable[str]

    def __post_init__(self) -> None:
        self._responses: List[str] = list(self.outputs)
        if not self._responses:
            raise ValueError("DummyAI requires at least one response")
        self._index = 0

    def __call__(self, prompt: str) -> str:
        response = self._responses[self._index % len(self._responses)]
        self._index += 1
        # Simulate the AI processing the prompt
        time.sleep(0.05)
        return response.replace("{prompt}", prompt)


class DemoScorer(StateScorer):
    """Deterministic scorer cycling through fixed scores."""

    def __init__(self, scores: List[float]) -> None:
        super().__init__()
        self._values = scores
        self._index = 0

    def reset(self) -> None:
        self._index = 0

    def score(self, text: str) -> float:  # type: ignore[override]
        value = self._values[self._index % len(self._values)]
        self._index += 1
        self._last_metrics = {
            "lexical_diversity": value,
            "entropy_like": max(0.0, min(1.0, value)),
            "length_delta": 0.1,
        }
        return value


def branch_response(augmented_prompt: str, previous_output: str, instruction: str | None) -> str:
    header = instruction or "(no instruction)"
    return f"{header}\n--- Original Output ---\n{previous_output}"


def make_router(log_path: Path, ai: DummyAI, scorer: DemoScorer) -> NoStallRouter:
    router = NoStallRouter(
        ai,
        scorer=scorer,
        loop_detector=LoopDetector(),
        switch_policy=SwitchPolicy(score_floor=0.8, fallback_routes=("summarize", "clarify")),
        context_monitor=ContextMonitor(max_tokens=10000),
        checkpoint_manager=CheckpointManager(last_n=3),
        routes={
            "clarify": branch_response,
            "summarize": branch_response,
            "invert": branch_response,
            "self_explain": branch_response,
        },
        logger=StateLogger(log_path),
        report_interval=1,
    )
    return router


def main() -> None:
    output_path = Path("logs/no_stall_example.jsonl")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print("--- Test 1: Context Full Trigger ---")
    # Create a prompt that will exceed 80% of 10000 tokens (8000 tokens)
    # 8001 tokens * 4 chars/token = 32004 chars
    long_prompt = "a" * 32004
    context_ai = DummyAI(["This is a good response."])
    # Scores are increasing to avoid stall detection
    context_scorer = DemoScorer([0.9, 0.91, 0.92, 0.93, 0.94])
    router = make_router(output_path, context_ai, context_scorer)

    print(f"Prompt length = {len(long_prompt)} (should trigger context summary)")
    router.reset()
    record = router.run(long_prompt, metadata={"run": "context_test"})

    print("\n--- Test 1b: Context Not Full ---")
    short_prompt = "a" * 100
    print(f"Prompt length = {len(short_prompt)} (should NOT trigger context summary)")
    router.reset()
    record = router.run(short_prompt, metadata={"run": "context_test_not_full"})


    print("\n--- Test 2: Hidden Stall Trigger ---")
    # This AI repeats the same low-quality output
    stall_ai = DummyAI(["I am stuck on this point."] * 5)
    # The score is not improving
    stall_scorer = DemoScorer([0.5, 0.5, 0.5, 0.5, 0.5])
    router = make_router(output_path, stall_ai, stall_scorer)
    router.reset()

    prompt = "How to solve this complex problem?"
    for i in range(3):
        print(f"\nIteration {i+1}:")
        record = router.run(prompt, metadata={"run": f"stall_test_{i+1}"})


if __name__ == "__main__":
    main()
