from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.analysis.structure_weight_analysis import (
    collect_records,
    collect_step_sequence_records,
    recommended_weights,
    resolve_inputs,
    summarize_lambda_seq,
    summarize_patch_strategy_xp,
    summarize_step_sequence_patterns,
    summarize_by_mode,
)


def test_summary_and_recommendation_from_jsonl(tmp_path: Path) -> None:
    rows = [
        {
            "ultra_payload": {
                "structure_strategy_mode": "research_opt",
                "structure_selected_mode": {"mode": "OS-B", "mini_id": "m1"},
                "avg_sigma": 0.95,
                "law_score": 0.85,
                "cost": 1.1,
                "drift_after": 0.04,
                "success": True,
            }
        },
        {
            "ultra_payload": {
                "structure_strategy_mode": "research_opt",
                "structure_selected_mode": {"mode": "OS-A", "mini_id": "m2"},
                "avg_sigma": 0.90,
                "law_score": 0.80,
                "cost": 1.4,
                "drift_after": 0.08,
                "success": True,
            }
        },
        {
            "ultra_payload": {
                "structure_strategy_mode": "research_opt",
                "structure_selected_mode": {"mode": "OS-A", "mini_id": "m3"},
                "avg_sigma": 0.45,
                "law_score": 0.30,
                "cost": 2.4,
                "drift_after": 0.35,
                "success": False,
                "failure_cause": {
                    "law_reject": ["law_A", "law_B"],
                    "sigma_drop": [{"node": "N3", "delta": -0.25}],
                    "cost_spike": [{"node": "N5", "cost_before": 0.5, "cost_after": 1.6}],
                    "mini_bias": {"mini_id": "m3", "ratio": 0.72},
                    "structure_mismatch": ["missing_edge"],
                },
            }
        },
    ]
    path = tmp_path / "sample.jsonl"
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")

    files = resolve_inputs([str(path)], [])
    records = collect_records(files)
    summary = summarize_by_mode(records)
    rec = recommended_weights(summary)

    assert "research_opt" in summary
    assert summary["research_opt"]["samples"] == 3
    assert summary["research_opt"]["success_rate"] is not None
    assert summary["research_opt"]["correlations"]["success_vs_avg_sigma"] is not None
    assert "failure_metrics" in summary["research_opt"]
    assert (
        summary["research_opt"]["correlations"]["fail_rate_vs_law_reject_count"] is not None
        or summary["research_opt"]["failure_metrics"]["avg_law_reject_count"] is not None
    )
    assert "research_opt" in rec
    w = rec["research_opt"]
    assert abs(w["cost"] + w["sigma"] + w["law"] - 1.0) < 1e-9


def test_recommendation_falls_back_when_correlation_unavailable(tmp_path: Path) -> None:
    # success が単一値のみ -> 相関未定義
    rows = [
        {
            "structure_strategy_mode": "robust_opt",
            "structure_selected_mode": {"mode": "OS-C"},
            "avg_sigma": 0.8,
            "law_score": 0.7,
            "cost": 1.0,
            "drift_after": 0.1,
            "success": True,
        }
    ]
    path = tmp_path / "one.json"
    path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")

    records = collect_records(resolve_inputs([str(path)], []))
    summary = summarize_by_mode(records)
    rec = recommended_weights(summary)
    assert rec["robust_opt"] == {"cost": 0.5, "sigma": 0.3, "law": 0.2}


def test_patch_strategy_xp_summary() -> None:
    rows = [
        {"patch_strategy": "schema_clamp", "success": True},
        {"patch_strategy": "schema_clamp", "success": False},
        {"patch_strategy": "length_limit", "success": True},
    ]
    xp = summarize_patch_strategy_xp(rows)
    assert xp["schema_clamp"]["trials"] == 2.0
    assert xp["schema_clamp"]["success_rate"] == 0.5
    assert xp["length_limit"]["success_rate"] == 1.0


def test_step_sequence_pattern_summary(tmp_path: Path) -> None:
    path = tmp_path / "step_sequence_patterns_20260214.jsonl"
    path.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "sequence_key": "ft:a>b>c|cause:x>y>z",
                        "final_success": True,
                        "patch_strategy": "schema_clamp",
                        "sequence": [{"failure_type": "a"}],
                    },
                    ensure_ascii=False,
                ),
                json.dumps(
                    {
                        "sequence_key": "ft:a>b>c|cause:x>y>z",
                        "final_success": False,
                        "patch_strategy": "schema_clamp",
                        "sequence": [{"failure_type": "b"}],
                    },
                    ensure_ascii=False,
                ),
            ]
        ),
        encoding="utf-8",
    )
    rows = collect_step_sequence_records([path])
    summary = summarize_step_sequence_patterns(rows)
    assert summary["record_count"] == 2
    assert summary["top_sequences"]
    assert "ft:a>b>c|cause:x>y>z" in summary["patch_matrix"]


def test_lambda_seq_summary() -> None:
    rows = [
        {"lambda_seq_used": 0.2, "success": True, "mode": "research_opt", "router_dominant_cause": "sigma_drop"},
        {"lambda_seq_used": 0.1, "success": False, "mode": "robust_opt", "router_dominant_cause": "law_reject"},
    ]
    out = summarize_lambda_seq(rows)
    assert out["count"] == 2
    assert out["avg"] is not None
    assert "research_opt" in out["by_mode_avg"]
