from __future__ import annotations

from no_stall_ai.no_stall.dashboard.build_structure_strategy_dashboard import _extract_records_from_payload


def test_extract_records_from_payload_includes_router_fields() -> None:
    payload = {
        "timestamp": "2026-02-14T10:00:00+00:00",
        "ultra_payload": {"timestamp": "2026-02-14T10:00:00+00:00"},
        "avg_sigma": 0.88,
        "law_score": 0.72,
        "cost": 1.24,
        "drift_after": 0.02,
        "success": True,
        "structure_selected_mode": "modeA",
        "structure_strategy_mode": "research_opt",
        "router_selected_mode": "robust_opt",
        "router_default_mode": "research_opt",
        "router_reason": "dominant sigma_drop",
        "router_dominant_cause": "sigma_drop",
        "router_confidence": 0.69,
    }

    records = _extract_records_from_payload(payload)
    assert len(records) == 1
    rec = records[0]
    assert rec["router_selected_mode"] == "robust_opt"
    assert rec["router_default_mode"] == "research_opt"
    assert rec["router_dominant_cause"] == "sigma_drop"
    assert rec["router_confidence"] == 0.69
