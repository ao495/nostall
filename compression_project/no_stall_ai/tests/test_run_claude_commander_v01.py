"""run_claude_commander_v01 の judge / 再試行判定のテスト。

PR #4 Codex レビュー指摘: 5秒以内の失敗が内容にかかわらず input_error（再試行不可）
になり、通信エラーやレート制限が再試行されなかった。
"""

import pytest

import run_claude_commander_v01 as cmd
from run_claude_commander_v01 import ClaudeResult, judge, should_retry


def _fail(stderr, exit_code=1, latency_ms=100.0):
    return ClaudeResult(exit_code=exit_code, latency_ms=latency_ms, stdout_head="", stderr=stderr)


@pytest.mark.parametrize(
    "stderr, exit_code, category, reason",
    [
        ("Error: connection reset by peer", 1, "tool_error", "import_error"),
        ("network is unreachable", 1, "tool_error", "import_error"),
        ("ECONNREFUSED 127.0.0.1:443", 1, "tool_error", "import_error"),
        ("503 Service Unavailable", 1, "tool_error", "import_error"),
        ("rate limit exceeded", 1, "runtime_error", "rate_limit"),
        ("429 Too Many Requests", 1, "runtime_error", "rate_limit"),
        ("API overloaded, try again", 1, "runtime_error", "rate_limit"),
        ("", 429, "runtime_error", "rate_limit"),
        ("request timed out", 1, "runtime_error", "timeout"),
    ],
)
def test_fast_transient_failures_are_retryable(stderr, exit_code, category, reason):
    j = judge(_fail(stderr, exit_code=exit_code, latency_ms=100.0))
    assert (j.error_category, j.reason_code) == (category, reason)
    assert should_retry(j.error_category) is True


def test_fast_unknown_failure_is_still_input_error():
    j = judge(_fail("error: unknown option '--foo'", latency_ms=100.0))
    assert (j.error_category, j.reason_code) == ("input_error", "assertion_error")
    assert should_retry(j.error_category) is False


def test_slow_unknown_failure_is_unknown_error():
    j = judge(_fail("something odd happened", latency_ms=8000.0))
    assert j.error_category == "unknown_error"


def test_word_containing_rate_is_not_rate_limit():
    # 旧実装は "rate" の部分一致で generate 等も rate_limit 扱いしていた
    j = judge(_fail("failed to generate output", latency_ms=8000.0))
    assert j.error_category == "unknown_error"


def test_success_has_no_category():
    j = judge(ClaudeResult(exit_code=0, latency_ms=100.0, stdout_head="ok", stderr=""))
    assert j.success and j.error_category is None


def test_retry_loop_retries_fast_rate_limit(monkeypatch):
    results = iter([
        _fail("rate limit exceeded"),
        _fail("connection reset by peer"),
        ClaudeResult(exit_code=0, latency_ms=50.0, stdout_head="ok", stderr=""),
    ])
    monkeypatch.setattr(cmd, "run_claude", lambda prompt, timeout_sec=30: next(results))
    monkeypatch.setattr(cmd.time, "sleep", lambda s: None)
    result, attempts = cmd.run_claude_with_retry("hi", max_retries=3)
    assert attempts == 3
    assert result.exit_code == 0


def test_retry_loop_stops_on_input_error(monkeypatch):
    calls = []

    def fake(prompt, timeout_sec=30):
        calls.append(1)
        return _fail("error: unknown option '--foo'")

    monkeypatch.setattr(cmd, "run_claude", fake)
    monkeypatch.setattr(cmd.time, "sleep", lambda s: None)
    _, attempts = cmd.run_claude_with_retry("hi", max_retries=3)
    assert attempts == 1 and len(calls) == 1
