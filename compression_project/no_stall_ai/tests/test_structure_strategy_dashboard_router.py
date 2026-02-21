from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.dashboard.build_structure_strategy_dashboard import build_dashboard_payload


def test_dashboard_payload_contains_router_block(tmp_path: Path) -> None:
    mode_config = tmp_path / "structure_modes.json"
    mode_config.write_text(
        (
            '{"default_mode":"research_opt","modes":{"research_opt":{"cost":0.2,"sigma":0.4,"law":0.4}}}'
        ),
        encoding="utf-8",
    )

    records = [
        {
            "timestamp": "2026-02-14T10:00:00+00:00",
            "mode": "research_opt",
            "selected_mode": "OS-A",
            "success": True,
            "avg_sigma": 0.8,
            "law_score": 0.7,
            "cost": 1.1,
            "drift_after": 0.01,
            "router_selected_mode": "robust_opt",
            "router_dominant_cause": "sigma_drop",
            "router_confidence": 0.75,
        },
        {
            "timestamp": "2026-02-14T11:00:00+00:00",
            "mode": "research_opt",
            "selected_mode": "OS-B",
            "success": False,
            "avg_sigma": 0.5,
            "law_score": 0.4,
            "cost": 1.8,
            "drift_after": 0.07,
            "router_selected_mode": "structure_opt",
            "router_dominant_cause": "cost_spike",
            "router_confidence": 0.61,
        },
    ]

    payload = build_dashboard_payload(records=records, mode_config_path=mode_config, bucket="hour")
    router = payload["router"]
    assert router["bucket_type"] == "hour"
    assert "robust_opt" in router["router_modes"]
    assert "sigma_drop" in router["causes"]
    assert isinstance(router["confidence_series"], list)
    assert "structure_opt" in router["mode_success_rate"]

