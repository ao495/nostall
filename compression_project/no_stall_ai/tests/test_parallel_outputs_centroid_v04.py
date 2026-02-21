from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.net_mini.build_parallel_outputs_v01 import (
    _select_centroid_claim,
    build_parallel_outputs_v01,
)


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


def test_parallel_outputs_centroid_v04_representative_claim(tmp_path: Path) -> None:
    claims = [
        "例外処理を関数化すると保守性が向上する",
        "エラー処理を外出しにすることでコードの保守性が増す",
        "例外ハンドリングを切り出すとコードが整理される",
        "関数で例外処理をまとめれば読みやすさが上がる",
    ]
    expected_rep = _select_centroid_claim(claims)
    assert expected_rep

    raw = tmp_path / "raw_parallel_results.jsonl"
    out = tmp_path / "parallel_outputs.json"
    log = tmp_path / "parallel_outputs_log.json"
    cfg = tmp_path / "relaxed.json"
    cfg.write_text(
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
    rows = [_row(c, f"m{i+1}") for i, c in enumerate(claims)]
    raw.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")

    res = build_parallel_outputs_v01(
        input_jsonl=raw,
        output_json=out,
        log_json=log,
        config_json=cfg,
    )
    assert res["group_count"] == 2

    payload = json.loads(out.read_text(encoding="utf-8"))
    out_claims = {x["claim"] for x in payload.get("entries", [])}
    assert expected_rep in out_claims

    log_payload = json.loads(log.read_text(encoding="utf-8"))
    metrics = log_payload.get("cluster_metrics", [])
    assert isinstance(metrics, list)
    assert len(metrics) == res["group_count"]
    for m in metrics:
        assert int(m["cluster_size"]) >= 1
        assert float(m["centroid_distance_mean"]) >= 0.0
        assert float(m["centroid_distance_std"]) >= 0.0
        assert float(m["centroid_representative_distance"]) >= 0.0
