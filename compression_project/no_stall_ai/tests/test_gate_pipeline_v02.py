from __future__ import annotations

from no_stall.gate_pipeline_v02 import run_gate_pipeline_v02


def test_gate_pipeline_v02_traces_hold_over_escalate() -> None:
    result = run_gate_pipeline_v02(
        {
            "confidence": "low",
            "stale_handoff": True,
            "recovered_from_log": False,
        }
    )
    assert result["version"] == "gate_pipeline_v02"
    assert result["single_decision"] == "hold"
    assert result["decision_trace"] == [
        "confidence=low -> hold",
        "stale_handoff=True -> escalate",
        "priority rule: hold wins over escalate",
    ]
    assert result["priority_trace"] == [
        "hold: present",
        "escalate: present",
        "manual_review: absent",
        "allow: absent",
    ]


def test_gate_pipeline_v02_traces_escalate_as_only_candidate() -> None:
    result = run_gate_pipeline_v02(
        {
            "confidence": "med",
            "stale_handoff": True,
            "recovered_from_log": False,
        }
    )
    assert result["single_decision"] == "escalate"
    assert result["decision_trace"][-1] == "priority rule: escalate selected as only candidate"


def test_gate_pipeline_v02_traces_fail_safe_hold() -> None:
    result = run_gate_pipeline_v02(
        {
            "confidence": "med",
            "stale_handoff": False,
            "recovered_from_log": False,
        }
    )
    assert result["candidates"] == []
    assert result["single_decision"] == "hold"
    assert result["decision_trace"] == [
        "no gate candidate mapped from signals",
        "fail-safe: no valid candidates -> hold",
    ]


def test_gate_pipeline_v02_does_not_execute_or_mutate() -> None:
    result = run_gate_pipeline_v02(
        {
            "confidence": "high",
            "stale_handoff": False,
            "recovered_from_log": False,
        }
    )
    assert result["single_decision"] == "allow"
    assert "execution_result" not in result
    assert "mutation" not in result
