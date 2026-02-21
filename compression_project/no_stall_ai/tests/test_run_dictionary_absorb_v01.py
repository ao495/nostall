from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.dictionary.run_dictionary_absorb_v01 import run_dictionary_absorb_v01


def _entry(claim: str, pattern_name: str) -> dict:
    return {
        "source": "web",
        "timestamp": "2026-02-20T12:34:56",
        "topic": "coding_error_handling",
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
            "drift_score": 0.12,
            "novelty_score": 0.58,
            "confidence": 0.89,
            "source_url": "https://example.com/article",
        },
    }


def test_run_dictionary_absorb_v01_writes_summary(tmp_path: Path) -> None:
    input_json = tmp_path / "net_mini_knowledge_v01.json"
    dictionary_dir = tmp_path / "dictionary"
    output_json = tmp_path / "dictionary_absorb_result_v01.json"

    payload = [
        _entry("エラー処理は例外型ごとに分離すると保守性が上がる", "exception-split"),
        _entry("エラー処理は例外型ごとに分離すると保守性が上がる", "exception-split-io"),
    ]
    input_json.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    out = run_dictionary_absorb_v01(
        input_json=input_json,
        dictionary_dir=dictionary_dir,
        output_json=output_json,
    )
    assert out == output_json
    assert output_json.exists()
    result = json.loads(output_json.read_text(encoding="utf-8"))
    assert result["status"] == "ok"
    assert result["processed"] == 2
    assert result["absorbed_new"] >= 1
    assert result["merged_partial"] >= 1


def test_run_dictionary_absorb_v01_skips_invalid_input(tmp_path: Path) -> None:
    input_json = tmp_path / "missing.json"
    dictionary_dir = tmp_path / "dictionary"
    output_json = tmp_path / "dictionary_absorb_result_v01.json"

    run_dictionary_absorb_v01(
        input_json=input_json,
        dictionary_dir=dictionary_dir,
        output_json=output_json,
    )
    result = json.loads(output_json.read_text(encoding="utf-8"))
    assert result["status"] == "skipped"
    assert result["processed"] == 0


def test_run_dictionary_absorb_v01_accepts_entries_wrapper(tmp_path: Path) -> None:
    input_json = tmp_path / "net_mini_knowledge_v01.json"
    dictionary_dir = tmp_path / "dictionary"
    output_json = tmp_path / "dictionary_absorb_result_v01.json"

    wrapped = {
        "entries": [
            _entry("例外型ごとに処理を分離すると保守性が上がる", "exception-split"),
        ]
    }
    input_json.write_text(json.dumps(wrapped, ensure_ascii=False), encoding="utf-8")

    run_dictionary_absorb_v01(
        input_json=input_json,
        dictionary_dir=dictionary_dir,
        output_json=output_json,
    )
    result = json.loads(output_json.read_text(encoding="utf-8"))
    assert result["status"] == "ok"
    assert result["processed"] == 1
    assert result["absorbed_new"] == 1
