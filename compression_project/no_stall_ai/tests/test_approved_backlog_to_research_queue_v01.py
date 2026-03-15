from __future__ import annotations

import json
from pathlib import Path

from no_stall.research.approved_backlog_to_research_queue_v01 import (
    run_approved_backlog_to_research_queue_v01,
)


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def test_approved_backlog_to_research_queue_v01_enqueues_only_approved(tmp_path: Path) -> None:
    review_jsonl = tmp_path / "research_backlog_review_v01.jsonl"
    out_queue_jsonl = tmp_path / "approved_research_queue_v01.jsonl"
    out_summary_json = tmp_path / "approved_backlog_to_queue_summary_v01.json"
    queue_root = tmp_path / "queue"

    _write_jsonl(
        review_jsonl,
        [
            {
                "backlog_item_id": "backlog_001",
                "source_type": "strategy_proposal",
                "source_id": "planprop_001",
                "priority_score": 0.9,
                "suggested_template": "ceiling_break_template",
                "decision": "approved",
                "review_required": True,
                "confidence": 0.82,
            },
            {
                "backlog_item_id": "backlog_002",
                "source_type": "hypothesis",
                "source_id": "H001",
                "priority_score": 0.6,
                "suggested_template": "diversity_recovery_template",
                "decision": "deferred",
                "review_required": True,
                "confidence": 0.7,
            },
            {
                "backlog_item_id": "backlog_003",
                "source_type": "signal",
                "source_id": "sig_001",
                "priority_score": 0.2,
                "suggested_template": "signal_followup_template",
                "decision": "rejected",
                "review_required": True,
                "confidence": 0.2,
            },
        ],
    )

    summary = run_approved_backlog_to_research_queue_v01(
        review_jsonl=review_jsonl,
        out_approved_queue_jsonl=out_queue_jsonl,
        out_summary_json=out_summary_json,
        queue_root_dir=str(queue_root),
        top_n=50,
    )
    assert summary["version"] == "approved_backlog_to_research_queue_v01"
    assert summary["approved_count"] == 1
    assert summary["enqueued_count"] == 1
    assert summary["rejected_count"] == 0
    assert out_queue_jsonl.exists()
    assert out_summary_json.exists()

    rows = [json.loads(x) for x in out_queue_jsonl.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 1
    assert rows[0]["status"] == "enqueued"
    assert rows[0]["kind"] == "mutation_variance_test"
    queue_rows = [
        json.loads(x)
        for x in (queue_root / "research_queue.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]
    assert len(queue_rows) >= 1
    latest = queue_rows[-1]
    params = latest.get("params") or {}
    assert params.get("_from_approved_backlog") is True
    assert params.get("_source_id") == "planprop_001"
    assert params.get("_suggested_template") == "ceiling_break_template"


def test_approved_backlog_to_research_queue_v01_skips_duplicates(tmp_path: Path) -> None:
    review_jsonl = tmp_path / "research_backlog_review_v01.jsonl"
    out_queue_jsonl = tmp_path / "approved_research_queue_v01.jsonl"
    out_summary_json = tmp_path / "approved_backlog_to_queue_summary_v01.json"
    queue_root = tmp_path / "queue"
    queue_root.mkdir(parents=True, exist_ok=True)

    # Existing queue row with same source_id + template pair.
    _write_jsonl(
        queue_root / "research_queue.jsonl",
        [
            {
                "task_id": "task_existing",
                "params": {
                    "_source_id": "planprop_dup",
                    "_suggested_template": "ceiling_break_template",
                },
            }
        ],
    )
    _write_jsonl(
        review_jsonl,
        [
            {
                "backlog_item_id": "backlog_dup",
                "source_type": "strategy_proposal",
                "source_id": "planprop_dup",
                "priority_score": 0.88,
                "suggested_template": "ceiling_break_template",
                "decision": "approved",
                "review_required": True,
                "confidence": 0.8,
            }
        ],
    )

    summary = run_approved_backlog_to_research_queue_v01(
        review_jsonl=review_jsonl,
        out_approved_queue_jsonl=out_queue_jsonl,
        out_summary_json=out_summary_json,
        queue_root_dir=str(queue_root),
        top_n=50,
    )
    assert summary["approved_count"] == 1
    assert summary["enqueued_count"] == 0
    assert summary["skipped_duplicate_count"] >= 1
    rows = [json.loads(x) for x in out_queue_jsonl.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 1
    assert rows[0]["status"] == "skipped_duplicate"
