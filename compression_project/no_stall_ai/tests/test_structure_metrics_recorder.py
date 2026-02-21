from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.parallel.structure_metrics_recorder import (
    attach_structure_metrics,
    persist_structure_metrics,
)


def test_attach_structure_metrics_sets_expected_fields() -> None:
    ultra = {"structure_strategy_mode": "research_opt"}
    out = attach_structure_metrics(
        ultra,
        {
            "avg_sigma": 0.91,
            "law_score": 0.73,
            "cost": 2.2,
            "drift_after": 0.09,
            "success": True,
        },
    )
    assert out["structure_avg_sigma"] == 0.91
    assert out["structure_law_score"] == 0.73
    assert out["structure_cost"] == 2.2
    assert out["structure_drift_after"] == 0.09
    assert out["structure_success"] is True
    assert out["structure_failure_cause"]["law_reject"] == []


def test_persist_structure_metrics_writes_jsonl(tmp_path: Path) -> None:
    log_path = tmp_path / "structure_metrics.jsonl"
    ultra = {
        "structure_strategy_mode": "robust_opt",
        "structure_selected_mode": {"mode": "OS-B", "mini_id": "m1"},
        "structure_avg_sigma": 0.95,
        "structure_law_score": 0.80,
        "structure_cost": 1.8,
        "structure_drift_after": 0.05,
        "structure_success": True,
        "structure_failure_cause": {
            "law_reject": ["law_A"],
            "sigma_drop": [{"node": "N-1", "delta": -0.2}],
            "cost_spike": [{"node": "N-2", "cost_before": 0.2, "cost_after": 0.9}],
            "mini_bias": {"mini_id": "m1", "ratio": 0.62},
            "structure_mismatch": ["edge_missing"],
        },
    }
    persist_structure_metrics(log_path, ultra, context={"route_mode": "local"})
    line = log_path.read_text(encoding="utf-8").strip()
    obj = json.loads(line)
    assert obj["structure_strategy_mode"] == "robust_opt"
    assert obj["avg_sigma"] == 0.95
    assert obj["route_mode"] == "local"
    assert obj["failure_law_reject_count"] == 1
    assert obj["failure_sigma_drop_avg"] > 0
    assert obj["failure_cost_spike_avg"] > 0
    assert obj["failure_mini_bias_ratio"] == 0.62
    assert obj["failure_dominant_cause"] != "none"
