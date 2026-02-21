"""Core tests for the no_stall_ai package."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Mapping

import pytest

pytest.skip("Skipping legacy top-level API compatibility tests", allow_module_level=True)

from no_stall_ai import (
    LoopDetector,
    NoStallRouter,
    PROMPTS,
    StateLogger,
    StateScorer,
    SwitchPolicy,
    TokenUsageMonitor,
    entropy_like,
    estimate_tokens,
    length_delta,
    lexical_diversity,
    notify,
    self_similarity,
)
from no_stall_ai.no_stall.context import EvaluationRecord


def test_prompts_dict_contains_required_entries() -> None:
    assert PROMPTS == {
        "clarify": "You may be repeating. Restate the main goal in one sentence.",
        "invert": "Try the opposite assumption or viewpoint.",
        "summarize": "Summarize all reasoning so far in 3 bullet points, then restart.",
    }


def test_metrics_behave_reasonably() -> None:
    text = "alpha beta beta"
    history = ["alpha beta", "gamma delta"]
    diversity = lexical_diversity(text)
    assert 0 < diversity <= 1
    similarity = self_similarity(text, history)
    assert 0 <= similarity <= 1
    assert length_delta("abcd", "ab") == 1.0
    assert 0 <= entropy_like(text) <= 1


def test_token_usage_monitor_tracks_ratio() -> None:
    monitor = TokenUsageMonitor(limit=10)
    assert estimate_tokens("") == 0
    added = monitor.add_text("one two three")
    assert added == 3
    monitor.add_tokens(2)
    assert monitor.tokens_used == 5
    assert monitor.remaining == 5
    assert pytest.approx(monitor.usage_ratio, rel=0, abs=1e-6) == 0.5
    monitor.reset()
    assert monitor.tokens_used == 0


def test_state_scorer_outputs_score_in_range() -> None:
    scorer = StateScorer()
    score = scorer.score("alpha beta")
    assert 0.0 <= score <= 1.0
    score_next = scorer.score("alpha beta gamma")
    assert 0.0 <= score_next <= 1.0
    assert {"lexical_diversity", "entropy_like", "length_delta"}.issubset(scorer.last_metrics.keys())


def test_loop_detector_flags_repeats() -> None:
    detector = LoopDetector(similarity_threshold=0.9, max_repeats=1)
    assert not detector.register("foo")
    assert detector.register("foo")


def test_state_logger_writes_jsonl(tmp_path: Path) -> None:
    logger = StateLogger(tmp_path / "events.jsonl")
    logger.write("debug", {"value": 1})
    line = (tmp_path / "events.jsonl").read_text(encoding="utf-8").strip()
    payload = json.loads(line)
    assert payload["event"] == "debug"
    assert payload["data"] == {"value": 1}
    assert "timestamp" in payload


def test_switch_policy_choose() -> None:
    policy = SwitchPolicy(score_floor=0.6, fallback_routes=("clarify", "summarize"))
    assert policy.choose(0.8, False) == "base"
    assert policy.choose(0.4, False) == "clarify"
    assert policy.choose(0.9, True) == "clarify"
    policy = SwitchPolicy(score_floor=0.6, default_route="base", fallback_routes=("invert",))
    assert policy.choose(0.4, False) == "invert"


def test_no_stall_router_switches_when_score_low(tmp_path: Path) -> None:
    class FixedScorer(StateScorer):
        def __init__(self, values: list[float]) -> None:
            super().__init__()
            self._values = values

        def score(self, text: str) -> float:  # type: ignore[override]
            value = self._values.pop(0)
            self._last_metrics = {
                "lexical_diversity": 0.3,
                "entropy_like": 0.3,
                "length_delta": 0.05,
            }
            return value

    events: list[tuple[str, str, Mapping[str, Any] | None]] = []

    def capture(event_type: str, message: str, ctx: Mapping[str, Any] | None = None) -> None:
        events.append((event_type, message, ctx or {}))

    scorer = FixedScorer([0.4, 0.8])
    detector = LoopDetector(similarity_threshold=0.9, max_repeats=1)
    policy = SwitchPolicy(score_floor=0.5, fallback_routes=("clarify",))
    logger = StateLogger(tmp_path / "router.jsonl")

    def clarify_route(augmented_prompt: str, previous: str, instruction: str | None) -> str:
        return (instruction or "").upper()

    router = NoStallRouter(
        base_call=lambda prompt: "repeat",
        scorer=scorer,
        loop_detector=detector,
        switch_policy=policy,
        routes={"clarify": clarify_route},
        logger=logger,
        notifier=capture,
    )

    record = router.run("prompt")
    assert record.route == "clarify"
    expected_prompt = f"{PROMPTS['clarify']}\n\nprompt"
    assert record.branch_prompt == expected_prompt

    log_lines = (tmp_path / "router.jsonl").read_text(encoding="utf-8").strip().splitlines()
    events_logged = [json.loads(line)["event"] for line in log_lines]
    for expected in {"run_start", "switch_proposed", "switch_executed", "run_end", "progress", "switch", "complete"}:
        assert expected in events_logged

    event_types = [evt for evt, _, _ in events]
    assert "progress" in event_types
    assert "switch" in event_types
    assert "complete" in event_types


def test_prompt_strings_and_notifier() -> None:
    record = EvaluationRecord(
        response="ok",
        score=0.5,
        route="base",
        metrics={"lexical_diversity": 0.3},
        looping=False,
        prompt="prompt",
        branch_prompt=None,
        metadata=None,
    )
    lines: list[str] = []

    def capture(event_type: str, message: str, ctx: Mapping[str, Any] | None = None) -> None:
        lines.append(event_type)

    router = NoStallRouter(
        base_call=lambda prompt: "stable",
        scorer=StateScorer(),
        loop_detector=LoopDetector(similarity_threshold=0.9, max_repeats=2),
        switch_policy=SwitchPolicy(score_floor=0.1),
        routes={},
        notifier=capture,
    )
    router.run("prompt")
    assert "complete" in lines


def test_cli_invocation(tmp_path: Path) -> None:
    log_path = tmp_path / "cli.jsonl"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "no_stall_ai",
            "--prompt",
            "demo prompt",
            "--log",
            str(log_path),
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    output_lines = [line for line in result.stdout.splitlines() if line.strip()]
    payload = json.loads(output_lines[-1])
    assert "route" in payload
    assert log_path.exists()
