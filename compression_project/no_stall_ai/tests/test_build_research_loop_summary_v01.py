from __future__ import annotations

import json
from pathlib import Path

from no_stall.research.build_research_loop_summary_v01 import build_research_loop_summary_v01


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def test_build_research_loop_summary_v01(tmp_path: Path) -> None:
    hypothesis_q = tmp_path / "hypothesis_queue_v01.jsonl"
    experiment_r = tmp_path / "experiment_registry_v01.jsonl"
    law_cand = tmp_path / "law_candidate_registry_v01.json"
    val_law = tmp_path / "validated_law_registry_v01.json"
    strat = tmp_path / "strategy_candidate_v01.json"
    plan = tmp_path / "research_plan_proposal_v01.jsonl"
    merged = tmp_path / "merged_research_backlog_v01.jsonl"
    review = tmp_path / "research_backlog_review_v01.jsonl"
    approved = tmp_path / "approved_research_queue_v01.jsonl"
    out_json = tmp_path / "research_loop_summary_v01.json"
    out_md = tmp_path / "research_loop_summary_v01.md"

    _write_jsonl(
        hypothesis_q,
        [
            {"signal_id": "sig_1", "hypothesis_id": "H1"},
            {"signal_id": "sig_2", "hypothesis_id": "H2"},
            {"signal_id": "sig_2", "hypothesis_id": "H3"},
        ],
    )
    _write_jsonl(
        experiment_r,
        [
            {"status": "needs_replication"},
            {"status": "needs_counterexample"},
            {"record_type": "adoption_decision"},
            {"record_type": "adoption_decision"},
        ],
    )
    law_cand.write_text(json.dumps({"candidate_count": 5}, ensure_ascii=False) + "\n", encoding="utf-8")
    val_law.write_text(json.dumps({"validated_law_count": 2}, ensure_ascii=False) + "\n", encoding="utf-8")
    strat.write_text(
        json.dumps({"strategy_candidates": [{"id": 1}, {"id": 2}, {"id": 3}]}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    _write_jsonl(
        plan,
        [
            {"record_type": "research_plan_proposal"},
            {"record_type": "research_plan_proposal"},
        ],
    )
    _write_jsonl(merged, [{"x": 1}, {"x": 2}, {"x": 3}, {"x": 4}])
    _write_jsonl(
        review,
        [
            {"decision": "approved"},
            {"decision": "approved"},
            {"decision": "deferred"},
            {"decision": "rejected"},
        ],
    )
    _write_jsonl(
        approved,
        [
            {"status": "enqueued"},
            {"status": "enqueued"},
            {"status": "skipped_duplicate"},
        ],
    )

    payload = build_research_loop_summary_v01(
        hypothesis_queue_jsonl=hypothesis_q,
        experiment_registry_jsonl=experiment_r,
        law_candidate_registry_json=law_cand,
        validated_law_registry_json=val_law,
        strategy_candidate_json=strat,
        research_plan_proposal_jsonl=plan,
        merged_backlog_jsonl=merged,
        backlog_review_jsonl=review,
        approved_to_queue_jsonl=approved,
        out_json=out_json,
        out_md=out_md,
    )
    assert payload["version"] == "research_loop_summary_v01"
    counts = payload["counts"]
    assert counts["signal_count"] == 2
    assert counts["hypothesis_count"] == 3
    assert counts["experiment_count"] == 4
    assert counts["needs_replication_count"] == 1
    assert counts["needs_counterexample_count"] == 1
    assert counts["adoption_decision_count"] == 2
    assert counts["law_candidate_count"] == 5
    assert counts["validated_law_count"] == 2
    assert counts["strategy_candidate_count"] == 3
    assert counts["research_plan_proposal_count"] == 2
    assert counts["merged_backlog_count"] == 4
    assert counts["approved_count"] == 2
    assert counts["deferred_count"] == 1
    assert counts["rejected_count"] == 1
    assert counts["queue_enqueued_count"] == 2
    assert counts["queue_duplicate_skip_count"] == 1

    funnel = payload["funnel_rates"]
    assert funnel["hypothesis_to_experiment_rate"] == round(4 / 3, 6)
    assert funnel["experiment_to_needs_counterexample_rate"] == 0.25
    assert funnel["candidate_to_validated_law_rate"] == 0.4
    assert funnel["strategy_proposal_to_approved_rate"] == round(2 / 3, 6)
    assert funnel["approved_to_queue_enqueued_rate"] == 1.0
    assert out_json.exists()
    assert out_md.exists()
    md = out_md.read_text(encoding="utf-8")
    assert "Research Loop Summary v01" in md
