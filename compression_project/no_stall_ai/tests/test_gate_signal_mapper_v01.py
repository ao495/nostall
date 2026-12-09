from __future__ import annotations

from no_stall.gate_signal_mapper_v01 import build_gate_candidates_v01, map_gate_signals_v01


def test_gate_signal_mapper_v01_low_confidence_maps_hold() -> None:
    mapped = map_gate_signals_v01(
        {
            "confidence": "low",
            "stale_handoff": False,
            "recovered_from_log": False,
        }
    )
    assert mapped["candidates"] == ["hold"]
    assert "confidence=low -> hold" in mapped["mapping_reason"]
    assert "single_decision" not in mapped


def test_gate_signal_mapper_v01_stale_handoff_maps_escalate() -> None:
    assert build_gate_candidates_v01(
        {
            "confidence": "med",
            "stale_handoff": True,
            "recovered_from_log": False,
        }
    ) == ["escalate"]


def test_gate_signal_mapper_v01_recovered_from_log_maps_manual_review() -> None:
    assert build_gate_candidates_v01(
        {
            "confidence": "med",
            "stale_handoff": False,
            "recovered_from_log": True,
        }
    ) == ["manual_review"]


def test_gate_signal_mapper_v01_high_confidence_maps_allow() -> None:
    assert build_gate_candidates_v01(
        {
            "confidence": "high",
            "stale_handoff": False,
            "recovered_from_log": False,
        }
    ) == ["allow"]


def test_gate_signal_mapper_v01_combines_candidates_without_deciding() -> None:
    mapped = map_gate_signals_v01(
        {
            "confidence": "low",
            "stale_handoff": True,
            "recovered_from_log": True,
        }
    )
    assert mapped["candidates"] == ["hold", "escalate", "manual_review"]
    assert "single_decision" not in mapped
