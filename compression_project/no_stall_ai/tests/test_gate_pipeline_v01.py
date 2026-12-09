from __future__ import annotations

from no_stall.gate_pipeline_v01 import run_gate_pipeline_v01


def test_gate_pipeline_v01_maps_then_resolves_hold() -> None:
    result = run_gate_pipeline_v01(
        {
            "confidence": "low",
            "stale_handoff": True,
            "recovered_from_log": False,
        }
    )
    assert result["version"] == "gate_pipeline_v01"
    assert result["signals"]["confidence"] == "low"
    assert result["candidates"] == ["hold", "escalate"]
    assert result["single_decision"] == "hold"
    assert result["source_candidates"] == ["hold", "escalate"]
    assert "confidence=low -> hold" in result["mapping_reason"]


def test_gate_pipeline_v01_maps_then_resolves_escalate() -> None:
    result = run_gate_pipeline_v01(
        {
            "confidence": "med",
            "stale_handoff": True,
            "recovered_from_log": False,
        }
    )
    assert result["candidates"] == ["escalate"]
    assert result["single_decision"] == "escalate"


def test_gate_pipeline_v01_maps_then_resolves_manual_review() -> None:
    result = run_gate_pipeline_v01(
        {
            "confidence": "med",
            "stale_handoff": False,
            "recovered_from_log": True,
        }
    )
    assert result["candidates"] == ["manual_review"]
    assert result["single_decision"] == "manual_review"


def test_gate_pipeline_v01_maps_then_resolves_allow() -> None:
    result = run_gate_pipeline_v01(
        {
            "confidence": "high",
            "stale_handoff": False,
            "recovered_from_log": False,
        }
    )
    assert result["candidates"] == ["allow"]
    assert result["single_decision"] == "allow"


def test_gate_pipeline_v01_fails_safe_to_hold_without_candidates() -> None:
    result = run_gate_pipeline_v01(
        {
            "confidence": "med",
            "stale_handoff": False,
            "recovered_from_log": False,
        }
    )
    assert result["candidates"] == []
    assert result["single_decision"] == "hold"
