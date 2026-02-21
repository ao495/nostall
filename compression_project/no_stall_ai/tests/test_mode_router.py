from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.strategy.mode_router import select_structure_strategy_mode


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def test_mode_router_switches_to_robust_for_sigma_drop(tmp_path: Path) -> None:
    log_dir = tmp_path / "parallel_logs"
    rows = [
        {
            "timestamp": "2026-02-14T00:00:00",
            "success": False,
            "failure_sigma_drop_avg": 0.30,
            "failure_cost_spike_avg": 0.02,
            "failure_law_reject_count": 0,
            "failure_mini_bias_ratio": 0.01,
            "failure_structure_mismatch_count": 0,
            "failure_dominant_cause": "sigma_drop",
        },
        {
            "timestamp": "2026-02-14T00:10:00",
            "success": False,
            "failure_sigma_drop_avg": 0.25,
            "failure_cost_spike_avg": 0.03,
            "failure_law_reject_count": 0,
            "failure_mini_bias_ratio": 0.02,
            "failure_structure_mismatch_count": 0,
            "failure_dominant_cause": "sigma_drop",
        },
    ]
    _write_jsonl(log_dir / "structure_metrics_20260214.jsonl", rows)

    decision = select_structure_strategy_mode(
        default_mode="structure_opt",
        metrics_log_dir=log_dir,
        min_confidence=0.2,
    )
    assert decision["selected_mode"] == "robust_opt"
    assert decision["dominant_cause"] == "sigma_drop"
    assert decision["reason"] == "dominant_failure_cause"


def test_mode_router_keeps_default_when_confidence_low(tmp_path: Path) -> None:
    log_dir = tmp_path / "parallel_logs"
    rows = [
        {
            "timestamp": "2026-02-14T00:00:00",
            "success": True,
            "failure_sigma_drop_avg": 0.01,
            "failure_cost_spike_avg": 0.01,
            "failure_law_reject_count": 0,
            "failure_mini_bias_ratio": 0.01,
            "failure_structure_mismatch_count": 0,
            "failure_dominant_cause": "none",
        }
    ]
    _write_jsonl(log_dir / "structure_metrics_20260214.jsonl", rows)

    decision = select_structure_strategy_mode(
        default_mode="research_opt",
        metrics_log_dir=log_dir,
        min_confidence=0.8,
    )
    assert decision["selected_mode"] == "research_opt"
    assert decision["reason"] == "default_mode"
