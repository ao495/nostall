from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.dictionary.dictionary_absorber_v01 import (
    absorb_entry,
    should_absorb,
)


def _valid_entry() -> dict:
    return {
        "source": "web",
        "timestamp": "2026-02-20T12:34:56",
        "topic": "coding_error_handling",
        "domain": "coding",
        "core": {
            "claim": "エラー処理は例外型ごとに分離すると保守性が上がる",
            "rationale": ["分岐が明快になる"],
            "patterns": [
                {
                    "name": "exception-split",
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


def test_should_absorb_accepts_valid_entry() -> None:
    ok, reason, quality = should_absorb(_valid_entry())
    assert ok is True
    assert reason == "ok"
    assert quality >= 0.62


def test_absorb_entry_merges_partial_and_skips_duplicate(tmp_path: Path) -> None:
    dictionary_dir = tmp_path / "dictionary"
    first = _valid_entry()
    second = _valid_entry()
    second["core"]["patterns"] = [  # type: ignore[index]
        {
            "name": "exception-split-io",
            "structure": ["try", "except", "io-handler"],
            "example": "IO例外で分岐",
        }
    ]

    r1 = absorb_entry(first, dictionary_dir=dictionary_dir)
    assert r1["status"] == "absorbed_new"

    r2 = absorb_entry(second, dictionary_dir=dictionary_dir)
    assert r2["status"] == "merged_partial"

    r3 = absorb_entry(second, dictionary_dir=dictionary_dir)
    assert r3["status"] == "skipped"
    assert r3["reason"] == "exact_duplicate"

    bucket = dictionary_dir / "knowledge_buckets" / "coding.jsonl"
    rows = [json.loads(x) for x in bucket.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 1
    patterns = rows[0]["core"]["patterns"]
    names = {p["name"] for p in patterns}
    assert "exception-split" in names
    assert "exception-split-io" in names
