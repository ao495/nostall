from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.net_mini.build_parallel_outputs_v01 import build_parallel_outputs_v01


def _row(claim: str, mini_id: str) -> dict:
    return {
        "domain": "coding",
        "claim": claim,
        "patterns": [{"name": "func", "structure": ["extract", "handler"], "example": "py"}],
        "rationale": ["..."],
        "drift_score": 0.2,
        "confidence": 0.8,
        "mini_id": mini_id,
        "timestamp": "2026-02-20T13:11:00",
    }


def test_parallel_outputs_config_v031_changes_group_count(tmp_path: Path) -> None:
    raw = tmp_path / "raw_parallel_results.jsonl"
    out_strict = tmp_path / "parallel_outputs_strict.json"
    log_strict = tmp_path / "parallel_outputs_log_strict.json"
    out_relaxed = tmp_path / "parallel_outputs_relaxed.json"
    log_relaxed = tmp_path / "parallel_outputs_log_relaxed.json"

    rows = [
        _row("例外処理を関数化すると保守性が向上する", "m1"),
        _row("エラー処理を外出しにすることでコードの保守性が増す", "m2"),
        _row("例外ハンドリングを切り出すとコードが整理される", "m3"),
        _row("関数で例外処理をまとめれば読みやすさが上がる", "m4"),
    ]
    raw.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")

    strict_cfg = tmp_path / "strict.json"
    strict_cfg.write_text(
        json.dumps(
            {
                "claim_similarity_threshold": 0.75,
                "embedding_similarity_threshold": 0.50,
                "hybrid_similarity_threshold": 0.50,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    relaxed_cfg = tmp_path / "relaxed.json"
    relaxed_cfg.write_text(
        json.dumps(
            {
                "claim_similarity_threshold": 0.75,
                "embedding_similarity_threshold": 0.20,
                "hybrid_similarity_threshold": 0.20,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    strict_res = build_parallel_outputs_v01(
        input_jsonl=raw,
        output_json=out_strict,
        log_json=log_strict,
        config_json=strict_cfg,
    )
    relaxed_res = build_parallel_outputs_v01(
        input_jsonl=raw,
        output_json=out_relaxed,
        log_json=log_relaxed,
        config_json=relaxed_cfg,
    )

    assert strict_res["group_count"] == 4
    assert relaxed_res["group_count"] == 2

