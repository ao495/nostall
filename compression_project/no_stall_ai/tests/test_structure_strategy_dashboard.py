from __future__ import annotations

import json
from pathlib import Path

import pytest

from no_stall_ai.no_stall.dashboard.build_structure_strategy_dashboard import (
    build_dashboard_payload,
    build_failure_attribution,
    build_mode_heatmap,
    build_scatter_points,
    build_time_series,
    build_weight_comparison,
    load_current_mode_weights,
    resolve_inputs,
)


def test_dashboard_builders_generate_expected_shapes(tmp_path: Path) -> None:
    records = [
        {
            "timestamp": "2026-02-14T10:00:00+00:00",
            "mode": "research_opt",
            "selected_mode": "OS-A",
            "avg_sigma": 0.9,
            "law_score": 0.8,
            "cost": 1.2,
            "drift_after": 0.1,
            "success": True,
        },
        {
            "timestamp": "2026-02-14T11:00:00+00:00",
            "mode": "research_opt",
            "selected_mode": "OS-B",
            "avg_sigma": 0.5,
            "law_score": 0.4,
            "cost": 2.0,
            "drift_after": 0.3,
            "success": False,
        },
    ]

    ts = build_time_series(records, bucket="hour")
    assert ts["bucket_type"] == "hour"
    assert "research_opt" in ts["per_mode"]

    scatter = build_scatter_points(records)
    assert len(scatter) == 2
    assert scatter[0]["mode"] == "research_opt"

    heatmap = build_mode_heatmap(records, bucket="hour")
    assert set(heatmap["modes"]) == {"OS-A", "OS-B"}

    failure = build_failure_attribution(records)
    assert "causes" in failure


def test_weight_comparison_and_payload(tmp_path: Path) -> None:
    mode_config = tmp_path / "structure_modes.json"
    mode_config.write_text(
        json.dumps(
            {
                "default_mode": "research_opt",
                "modes": {
                    "research_opt": {"cost": 0.2, "sigma": 0.4, "law": 0.4}
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    current = load_current_mode_weights(mode_config)
    cmp_data = build_weight_comparison(
        current=current,
        recommended={"research_opt": {"cost": 0.3, "sigma": 0.5, "law": 0.2}},
    )
    assert cmp_data["research_opt"]["delta"]["sigma"] == pytest.approx(0.1)

    payload = build_dashboard_payload(
        records=[
            {
                "timestamp": "2026-02-14T10:00:00+00:00",
                "mode": "research_opt",
                "selected_mode": "OS-A",
                "avg_sigma": 0.9,
                "law_score": 0.8,
                "cost": 1.0,
                "drift_after": 0.05,
                "success": True,
            },
            {
                "timestamp": "2026-02-14T12:00:00+00:00",
                "mode": "research_opt",
                "selected_mode": "OS-A",
                "avg_sigma": 0.4,
                "law_score": 0.2,
                "cost": 2.2,
                "drift_after": 0.3,
                "success": False,
                "failure_cause": {
                    "law_reject": ["law_A"],
                    "sigma_drop": [{"node": "N-3", "delta": -0.2}],
                    "cost_spike": [{"node": "N-9", "cost_before": 0.3, "cost_after": 1.1}],
                    "mini_bias": {"mini_id": "m9", "ratio": 0.6},
                    "structure_mismatch": ["invalid_edge"],
                },
                "failure_sigma_drop_avg": 0.2,
                "failure_cost_spike_avg": 0.8,
                "failure_mini_bias_ratio": 0.6,
                "failure_structure_mismatch_count": 1,
            },
        ],
        mode_config_path=mode_config,
        bucket="day",
    )
    assert payload["record_count"] == 2
    assert payload["summary"]["mode_count"] == 1
    assert "research_opt" in payload["weight_comparison"]
    assert "failure_attribution" in payload
    assert "causes" in payload["failure_attribution"]


def test_resolve_inputs_finds_structure_metrics_files(tmp_path: Path) -> None:
    root = tmp_path / "parallel_logs"
    root.mkdir(parents=True)
    target = root / "structure_metrics_20260214.jsonl"
    target.write_text("{}\n", encoding="utf-8")

    found = resolve_inputs([], str(root))
    assert target in found
