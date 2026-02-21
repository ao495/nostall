from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.net_mini.build_parallel_outputs_v01 import build_parallel_outputs_v01


def test_parallel_outputs_appends_history_jsonl(tmp_path: Path) -> None:
    raw = tmp_path / "raw_parallel_results.jsonl"
    out = tmp_path / "parallel_outputs.json"
    log = tmp_path / "parallel_outputs_log.json"
    hist = tmp_path / "parallel_outputs_history_v05.jsonl"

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

    res = build_parallel_outputs_v01(
        input_jsonl=raw,
        output_json=out,
        log_json=log,
        history_jsonl=hist,
    )
    assert res["output_count"] == 1
    assert hist.exists()

    lines = [ln for ln in hist.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1
    row = json.loads(lines[0])
    assert row["version"] == "v0.5"
    assert row["input_count"] == 1
    assert row["group_count"] >= 1
    assert "centroid_distance_mean_avg" in row
    assert "centroid_distance_std_avg" in row
    assert "centroid_representative_distance_avg" in row

