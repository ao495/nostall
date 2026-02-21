from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.net_mini.export_knowledge_v01 import export_knowledge_v01


def _entry(claim: str, pattern_name: str, drift: float = 0.12, confidence: float = 0.90) -> dict:
    return {
        "topic": "error_handling",
        "domain": "coding",
        "core": {
            "claim": claim,
            "rationale": ["分岐が明快になる"],
            "patterns": [
                {
                    "name": pattern_name,
                    "structure": ["try", "except", "specific-handler"],
                    "example": "Pythonの例外型別ハンドリング",
                }
            ],
            "counter_examples": [],
        },
        "meta": {
            "drift_score": drift,
            "confidence": confidence,
            "novelty_score": 0.42,
            "timestamp": "2026-02-20T12:34:56",
            "source": "net_mini_parallel",
        },
    }


def test_export_knowledge_v01_consolidates_majority(tmp_path: Path) -> None:
    input_json = tmp_path / "parallel_outputs.json"
    output_json = tmp_path / "net_mini_knowledge_v01.json"
    log_json = tmp_path / "export_log_v01.json"

    claim = "例外型ごとに処理を分離すると保守性が上がる"
    payload = [
        _entry(claim, "exception-split"),
        _entry(claim, "exception-split"),
        _entry(claim, "exception-split"),
        _entry("別の主張だが票数不足", "other-pattern"),
    ]
    input_json.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    log = export_knowledge_v01(input_json=input_json, output_json=output_json, log_json=log_json)
    assert log["status"] == "ok"
    assert output_json.exists()
    exported = json.loads(output_json.read_text(encoding="utf-8"))
    entries = exported.get("entries", [])
    assert len(entries) == 1
    assert entries[0]["domain"] == "coding"
    assert entries[0]["core"]["claim"] == claim
    assert entries[0]["meta"]["mini_votes"] == 3


def test_export_knowledge_v01_skips_and_removes_stale_output(tmp_path: Path) -> None:
    input_json = tmp_path / "parallel_outputs.json"
    output_json = tmp_path / "net_mini_knowledge_v01.json"
    log_json = tmp_path / "export_log_v01.json"

    # stale output should be removed on skipped_empty
    output_json.write_text('{"entries":[{"x":1}]}', encoding="utf-8")
    payload = [_entry("主張はあるがdrift高すぎる", "bad", drift=0.9, confidence=0.95)]
    input_json.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    log = export_knowledge_v01(input_json=input_json, output_json=output_json, log_json=log_json)
    assert log["status"] == "skipped_empty"
    assert not output_json.exists()
    assert log_json.exists()


def test_export_knowledge_v01_accepts_parallel_outputs_entries(tmp_path: Path) -> None:
    input_json = tmp_path / "parallel_outputs.json"
    output_json = tmp_path / "net_mini_knowledge_v01.json"
    log_json = tmp_path / "export_log_v01.json"

    payload = {
        "entries": [
            {
                "domain": "coding",
                "claim": "例外処理を関数分割すると保守性が向上する",
                "patterns": [
                    {
                        "name": "exception-split",
                        "structure": ["try", "except", "specific-handler"],
                        "example": "Python",
                    }
                ],
                "rationale": ["分岐の見通しが改善する"],
                "meta": {
                    "drift_score": 0.2,
                    "confidence": 0.75,
                    "votes": 4,
                    "source": "net_mini_parallel",
                    "timestamp": "2026-02-20T13:12:40",
                },
            }
        ]
    }
    input_json.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    log = export_knowledge_v01(input_json=input_json, output_json=output_json, log_json=log_json)
    assert log["status"] == "ok"
    exported = json.loads(output_json.read_text(encoding="utf-8"))
    entries = exported.get("entries", [])
    assert len(entries) == 1
    assert entries[0]["core"]["claim"] == "例外処理を関数分割すると保守性が向上する"
