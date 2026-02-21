from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.net_mini.build_parallel_outputs_v01 import build_parallel_outputs_v01


def _line(
    *,
    domain: str,
    claim: str,
    pattern_name: str,
    drift: float = 0.2,
    confidence: float = 0.7,
    mini_id: str = "mini_01",
) -> dict:
    return {
        "domain": domain,
        "claim": claim,
        "patterns": [
            {
                "name": pattern_name,
                "structure": ["try", "except", "specific-handler"],
                "example": "Python",
            }
        ],
        "rationale": ["分岐が明確になる"],
        "drift_score": drift,
        "confidence": confidence,
        "mini_id": mini_id,
        "timestamp": "2026-02-20T13:11:00",
    }


def test_parallel_outputs_grouping_and_majority(tmp_path: Path) -> None:
    raw = tmp_path / "raw_parallel_results.jsonl"
    out = tmp_path / "parallel_outputs.json"
    log = tmp_path / "parallel_outputs_log.json"

    claim = "例外処理を関数に切り出すと保守性が向上する"
    rows = [
        _line(domain="coding", claim=claim, pattern_name="exception-split", drift=0.10, confidence=0.80, mini_id="m1"),
        _line(domain="coding", claim=claim, pattern_name="exception-split", drift=0.20, confidence=0.70, mini_id="m2"),
        _line(domain="coding", claim=claim, pattern_name="exception-split-io", drift=0.30, confidence=0.60, mini_id="m3"),
    ]
    raw.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")

    result = build_parallel_outputs_v01(input_jsonl=raw, output_json=out, log_json=log)
    assert result["output_count"] == 1
    payload = json.loads(out.read_text(encoding="utf-8"))
    entries = payload.get("entries", [])
    assert len(entries) == 1
    e = entries[0]
    assert e["domain"] == "coding"
    assert e["claim"] == claim
    assert abs(float(e["meta"]["drift_score"]) - 0.2) < 1e-9
    assert abs(float(e["meta"]["confidence"]) - 0.7) < 1e-9
    assert int(e["meta"]["votes"]) == 3
    # majority vote: exception-split appears twice
    names = [p.get("name") for p in e["patterns"]]
    assert names == ["exception-split"]

