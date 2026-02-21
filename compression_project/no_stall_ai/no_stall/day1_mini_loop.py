"""Day 1 minimal learning loop for NoStall."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict

LAW_HISTORY_PATH = Path(__file__).resolve().parent / "day1_law_history.json"


def generate_problem() -> str:
    """Return a fixed candidate problem for Day 1."""
    return "Write a Python function that reverses a string."


def solve_problem(problem: str) -> str:
    """Provide a placeholder solution for the generated problem."""
    return """
def reverse_string(s: str) -> str:
    return s[::-1]
""".strip()


def evaluate(problem: str, solution: str) -> float:
    """Run a lightweight heuristic score for Day 1."""
    return 1.0 if "return s[::-1]" in solution else 0.0


def extract_delta(problem: str, solution: str, score: float) -> Dict[str, object]:
    """Turn the observed output into a simple delta/rule record."""
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "problem": problem,
        "rule": "Use slicing s[::-1] for reversing strings",
        "quality": score,
    }


def append_law(delta: Dict[str, object]) -> None:
    """Append the new delta to the law-history JSON file."""
    if LAW_HISTORY_PATH.exists():
        laws = json.loads(LAW_HISTORY_PATH.read_text())
    else:
        laws = []

    laws.append(delta)
    LAW_HISTORY_PATH.write_text(json.dumps(laws, indent=2, ensure_ascii=False))
    print("Added new law delta", delta)


def run_day1_loop() -> None:
    """Execute the Day 1 loop end-to-end."""
    problem = generate_problem()
    solution = solve_problem(problem)
    score = evaluate(problem, solution)
    delta = extract_delta(problem, solution, score)
    append_law(delta)
    print("Loop finished: score=", score)


if __name__ == "__main__":
    run_day1_loop()
