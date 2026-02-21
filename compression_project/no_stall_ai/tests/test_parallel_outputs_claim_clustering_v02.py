from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.net_mini.build_parallel_outputs_v01 import build_parallel_outputs_v01


def _line(claim: str, mini_id: str) -> dict:
    return {
        "domain": "coding",
        "claim": claim,
        "patterns": [{"name": "exception-split", "structure": ["try", "except"], "example": "py"}],
        "rationale": ["r"],
        "drift_score": 0.2,
        "confidence": 0.8,
        "mini_id": mini_id,
        "timestamp": "2026-02-20T13:11:00",
    }


def test_claim_clustering_merges_near_duplicate_claims(tmp_path: Path) -> None:
    raw = tmp_path / "raw_parallel_results.jsonl"
    out = tmp_path / "parallel_outputs.json"
    log = tmp_path / "parallel_outputs_log.json"

    # 句読点差分・言い回しの軽微差分は同一クラスタに寄せる
    rows = [
        _line("例外処理を関数分割すると保守性が向上する", "m1"),
        _line("例外処理を関数分割すると保守性が向上する。", "m2"),
        _line("例外処理を関数分割すれば保守性が向上する", "m3"),
    ]
    raw.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")

    res = build_parallel_outputs_v01(input_jsonl=raw, output_json=out, log_json=log)
    assert res["group_count"] == 1
    assert res["output_count"] == 1

    payload = json.loads(out.read_text(encoding="utf-8"))
    entries = payload.get("entries", [])
    assert len(entries) == 1
    assert int(entries[0]["meta"]["votes"]) == 3

