from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.net_mini.build_parallel_outputs_v01 import build_parallel_outputs_v01


def test_parallel_outputs_pipeline_stub_empty_input(tmp_path: Path) -> None:
    raw = tmp_path / "raw_parallel_results.jsonl"
    out = tmp_path / "parallel_outputs.json"
    log = tmp_path / "parallel_outputs_log.json"

    # empty file
    raw.write_text("", encoding="utf-8")
    res = build_parallel_outputs_v01(input_jsonl=raw, output_json=out, log_json=log)
    assert res["input_count"] == 0
    assert res["output_count"] == 0
    assert not out.exists()
    assert log.exists()


def test_parallel_outputs_pipeline_stub_e2e_counts(tmp_path: Path) -> None:
    raw = tmp_path / "raw_parallel_results.jsonl"
    out = tmp_path / "parallel_outputs.json"
    log = tmp_path / "parallel_outputs_log.json"

    rows = [
        {
            "domain": "coding",
            "claim": "例外処理を関数に切り出すと保守性が向上する",
            "patterns": [{"name": "p", "structure": ["a"], "example": ""}],
            "rationale": ["r"],
            "drift_score": 0.2,
            "confidence": 0.8,
            "mini_id": "m1",
            "timestamp": "2026-02-20T13:11:00",
        }
    ]
    raw.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")
    res = build_parallel_outputs_v01(input_jsonl=raw, output_json=out, log_json=log)
    assert res["input_count"] == 1
    assert res["group_count"] == 1
    assert res["output_count"] == 1
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert len(payload.get("entries", [])) == 1

