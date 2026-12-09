from __future__ import annotations

from no_stall.execution_candidate_v01 import build_execution_candidate_v01


def test_execution_candidate_v01_returns_candidate_for_allow() -> None:
    result = build_execution_candidate_v01(
        {
            "single_decision": "allow",
            "decision_reason": "allow selected from candidates [allow]",
        }
    )
    assert result == {
        "version": "execution_candidate_v01",
        "single_decision": "allow",
        "execution_candidate": {
            "type": "resume_handoff_refresh",
            "reason": "high confidence and no stale signals",
        },
        "candidate_reason": "allow decision permits a read-only execution candidate suggestion",
    }


def test_execution_candidate_v01_returns_none_for_hold() -> None:
    result = build_execution_candidate_v01({"single_decision": "hold"})
    assert result["execution_candidate"] is None
    assert result["candidate_reason"] == "no execution candidate because decision is hold"


def test_execution_candidate_v01_returns_none_for_escalate() -> None:
    result = build_execution_candidate_v01({"single_decision": "escalate"})
    assert result["execution_candidate"] is None
    assert result["candidate_reason"] == "no execution candidate because decision is escalate"


def test_execution_candidate_v01_does_not_execute_or_mutate() -> None:
    result = build_execution_candidate_v01({"single_decision": "allow"})
    assert "execution_result" not in result
    assert "mutation" not in result
