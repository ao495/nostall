from __future__ import annotations

from no_stall.gate_layer_v01 import resolve_gate_decision_v01


def test_gate_layer_v01_hold_beats_escalate() -> None:
    decision = resolve_gate_decision_v01(
        {
            "signals": {"confidence": "low", "stale_handoff": True},
            "candidates": ["hold", "escalate"],
        }
    )
    assert decision["single_decision"] == "hold"
    assert decision["source_candidates"] == ["hold", "escalate"]
    assert "confidence=low" in decision["decision_reason"]


def test_gate_layer_v01_escalate_beats_allow() -> None:
    decision = resolve_gate_decision_v01(
        {
            "signals": {"confidence": "high", "stale_handoff": True},
            "candidates": ["escalate", "allow"],
        }
    )
    assert decision["single_decision"] == "escalate"


def test_gate_layer_v01_manual_review_only() -> None:
    decision = resolve_gate_decision_v01(
        {
            "signals": {"recovered_from_log": True},
            "candidates": ["manual_review"],
        }
    )
    assert decision["single_decision"] == "manual_review"


def test_gate_layer_v01_allow_only() -> None:
    decision = resolve_gate_decision_v01(
        {
            "signals": {"confidence": "high"},
            "candidates": ["allow"],
        }
    )
    assert decision["single_decision"] == "allow"


def test_gate_layer_v01_invalid_or_missing_candidates_hold() -> None:
    decision = resolve_gate_decision_v01({"signals": {"confidence": "unknown"}})
    assert decision["single_decision"] == "hold"
    assert decision["source_candidates"] == []
    assert decision["decision_reason"] == "hold selected because no valid candidate was provided"
