from __future__ import annotations

from no_stall.gate_pipeline_v03 import build_weighted_trace_v03, run_gate_pipeline_v03


def test_gate_pipeline_v03_adds_weighted_trace_without_changing_decision() -> None:
    result = run_gate_pipeline_v03(
        {
            "confidence": "low",
            "stale_handoff": True,
            "recovered_from_log": False,
        }
    )
    assert result["version"] == "gate_pipeline_v03"
    assert result["single_decision"] == "hold"
    assert result["decision_trace"] == [
        "confidence=low -> hold",
        "stale_handoff=True -> escalate",
        "priority rule: hold wins over escalate",
    ]
    assert result["weighted_trace"] == [
        "confidence=low (0.8) -> strong hold signal",
        "stale_handoff=true (0.5) -> medium escalate signal",
        "recovered_from_log=false (0.0) -> no recovery signal",
    ]


def test_gate_pipeline_v03_weights_allow_as_weak_signal() -> None:
    result = run_gate_pipeline_v03(
        {
            "confidence": "high",
            "stale_handoff": False,
            "recovered_from_log": False,
        }
    )
    assert result["single_decision"] == "allow"
    assert result["weighted_trace"][0] == "confidence=high (0.4) -> weak allow signal"


def test_gate_pipeline_v03_weights_recovery_as_manual_review_signal() -> None:
    trace = build_weighted_trace_v03(
        {
            "confidence": "med",
            "stale_handoff": False,
            "recovered_from_log": True,
        }
    )
    assert trace == [
        "confidence=med (0.0) -> neutral confidence signal",
        "stale_handoff=false (0.0) -> no stale signal",
        "recovered_from_log=true (0.6) -> medium manual_review signal",
    ]


def test_gate_pipeline_v03_does_not_execute_or_mutate() -> None:
    result = run_gate_pipeline_v03(
        {
            "confidence": "high",
            "stale_handoff": False,
            "recovered_from_log": False,
        }
    )
    assert "execution_result" not in result
    assert "mutation" not in result
