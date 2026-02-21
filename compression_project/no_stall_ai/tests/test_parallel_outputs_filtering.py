from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.net_mini.build_parallel_outputs_v01 import build_parallel_outputs_v01


def _line(
    *,
    claim: str,
    patterns: list[dict],
    drift: float,
    confidence: float,
) -> dict:
    return {
        "domain": "coding",
        "claim": claim,
        "patterns": patterns,
        "rationale": ["r"],
        "drift_score": drift,
        "confidence": confidence,
        "mini_id": "m",
        "timestamp": "2026-02-20T13:11:00",
    }


def test_parallel_outputs_filtering_rules(tmp_path: Path) -> None:
    raw = tmp_path / "raw_parallel_results.jsonl"
    out = tmp_path / "parallel_outputs.json"
    log = tmp_path / "parallel_outputs_log.json"

    rows = [
        _line(  # high drift
            claim="高ドリフトのAPI応答は除外対象です",
            patterns=[{"name": "p1", "structure": ["a"], "example": ""}],
            drift=0.50,
            confidence=0.90,
        ),
        _line(  # low confidence
            claim="低信頼の分類結果は採用しない",
            patterns=[{"name": "p2", "structure": ["a"], "example": ""}],
            drift=0.10,
            confidence=0.40,
        ),
        _line(  # empty patterns
            claim="実験ノードの記録には構造が不足",
            patterns=[],
            drift=0.10,
            confidence=0.90,
        ),
        _line(  # short claim
            claim="短い主張",
            patterns=[{"name": "p4", "structure": ["a"], "example": ""}],
            drift=0.10,
            confidence=0.90,
        ),
    ]
    raw.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")

    result = build_parallel_outputs_v01(input_jsonl=raw, output_json=out, log_json=log)
    assert result["output_count"] == 0
    assert not out.exists()
    reasons = {x.get("reason") for x in result.get("filtered_groups", [])}
    assert "high_drift" in reasons
    assert "low_confidence" in reasons
    assert "missing_patterns" in reasons or "patterns_empty" in reasons
    assert "claim_too_short" in reasons
