from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.net_mini.build_parallel_outputs_v01 import (
    _claim_similarity,
    _claim_similarity_v03,
    build_parallel_outputs_v01,
)


def _row(claim: str, mini_id: str) -> dict:
    return {
        "domain": "api",
        "claim": claim,
        "patterns": [{"name": "backoff", "structure": ["retry", "exp-backoff"], "example": "http"}],
        "rationale": ["rate limit を緩和する"],
        "drift_score": 0.2,
        "confidence": 0.8,
        "mini_id": mini_id,
        "timestamp": "2026-02-20T13:11:00",
    }


def test_embedding_similarity_clusters_reordered_claims(tmp_path: Path) -> None:
    a = "APIの再試行を指数バックオフにする"
    b = "指数バックオフでAPI再試行を行う"
    assert _claim_similarity(a, b) < 0.75
    assert _claim_similarity_v03(a, b) >= 0.52

    raw = tmp_path / "raw_parallel_results.jsonl"
    out = tmp_path / "parallel_outputs.json"
    log = tmp_path / "parallel_outputs_log.json"
    rows = [_row(a, "m1"), _row(b, "m2")]
    raw.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")

    res = build_parallel_outputs_v01(input_jsonl=raw, output_json=out, log_json=log)
    # v0.3: reordered but similar claims should cluster into one group
    assert res["group_count"] == 1
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert len(payload.get("entries", [])) == 1
    assert int(payload["entries"][0]["meta"]["votes"]) == 2

