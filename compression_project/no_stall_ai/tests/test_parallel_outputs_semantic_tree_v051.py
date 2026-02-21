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


def test_semantic_integration_tree_v051_written(tmp_path: Path) -> None:
    raw = tmp_path / "raw_parallel_results.jsonl"
    out = tmp_path / "parallel_outputs.json"
    log = tmp_path / "parallel_outputs_log.json"
    tree = tmp_path / "parallel_integration_tree_v051.json"
    cfg = tmp_path / "integration_on.json"

    rows = [
        _row("例外処理を関数化すると保守性が向上する", "m1"),
        _row("エラー処理を外出しにすることでコードの保守性が増す", "m2"),
        _row("通信失敗時は指数バックオフで再試行する", "m3"),
        _row("ネットワーク障害時は指数バックオフ再試行を行う", "m4"),
    ]
    raw.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")

    # 統合を発火させるために閾値を緩める
    cfg.write_text(
        json.dumps(
            {
                "claim_similarity_threshold": 0.75,
                "embedding_similarity_threshold": 0.20,
                "hybrid_similarity_threshold": 0.20,
                "semantic_integration_distance_threshold": 1.0,
                "semantic_integration_max_std": 1.0,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    res = build_parallel_outputs_v01(
        input_jsonl=raw,
        output_json=out,
        log_json=log,
        config_json=cfg,
        integration_tree_json=tree,
    )

    assert res["pre_group_count"] >= 2
    assert res["integration_merges"] >= 1
    assert tree.exists()

    payload = json.loads(tree.read_text(encoding="utf-8"))
    assert payload["version"] == "v0.5.1"
    assert payload["integration_merges"] >= 1
    assert isinstance(payload.get("nodes"), list) and payload["nodes"]
    assert isinstance(payload.get("events"), list) and payload["events"]
    assert isinstance(payload.get("roots"), list) and payload["roots"]

