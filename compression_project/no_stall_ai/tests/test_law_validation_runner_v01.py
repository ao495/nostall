from __future__ import annotations

import json
from pathlib import Path

from no_stall.research.law_validation_runner_v01 import run_law_validation_runner_v01


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def test_law_validation_runner_v01_writes_results_for_selected_candidates(tmp_path: Path) -> None:
    candidates_jsonl = tmp_path / "law_candidate_registry_v01.jsonl"
    out_results = tmp_path / "law_validation_results_v01.jsonl"
    _write_jsonl(
        candidates_jsonl,
        [
            {
                "law_candidate_id": "lawcand_001",
                "replication_key": "H001:mutation_variance_test",
                "hypothesis_id": "H001",
                "avg_evidence_score": 0.82,
                "global_confirmation_rate": 0.9,
                "global_retraction_ratio": 0.0,
            },
            {
                "law_candidate_id": "lawcand_002",
                "replication_key": "H002:diversity_expansion",
                "hypothesis_id": "H002",
                "avg_evidence_score": 0.61,
                "global_confirmation_rate": 0.65,
                "global_retraction_ratio": 0.0,
            },
            {
                "law_candidate_id": "lawcand_003",
                "replication_key": "H003:law_validation",
                "hypothesis_id": "H003",
                "avg_evidence_score": 0.2,
                "global_confirmation_rate": 0.3,
                "global_retraction_ratio": 0.2,
            },
        ],
    )

    payload = run_law_validation_runner_v01(
        candidate_registry_jsonl=candidates_jsonl,
        out_results_jsonl=out_results,
        top_n=2,
        min_validation_score=0.55,
        max_allowed_retraction_ratio=0.05,
    )
    assert payload["version"] == "law_validation_runner_v01"
    assert payload["candidate_count"] == 3
    assert payload["selected_candidate_count"] == 2
    assert payload["validation_result_count"] == 4
    assert payload["passed_count"] >= 1

    rows = [json.loads(x) for x in out_results.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 4
    cand_ids = {r["law_candidate_id"] for r in rows}
    assert cand_ids == {"lawcand_001", "lawcand_002"}
    ctx = {r["validation_context_type"] for r in rows}
    assert ctx == {"adjacent_param", "cross_benchmark"}
    assert all(r["record_type"] == "law_validation_result" for r in rows)


def test_law_validation_runner_v01_fails_when_retraction_ratio_too_high(tmp_path: Path) -> None:
    candidates_jsonl = tmp_path / "law_candidate_registry_v01.jsonl"
    out_results = tmp_path / "law_validation_results_v01.jsonl"
    _write_jsonl(
        candidates_jsonl,
        [
            {
                "law_candidate_id": "lawcand_bad_001",
                "replication_key": "H900:mutation_variance_test",
                "hypothesis_id": "H900",
                "avg_evidence_score": 0.95,
                "global_confirmation_rate": 0.99,
                "global_retraction_ratio": 0.5,
            }
        ],
    )

    payload = run_law_validation_runner_v01(
        candidate_registry_jsonl=candidates_jsonl,
        out_results_jsonl=out_results,
        top_n=1,
        min_validation_score=0.2,
        max_allowed_retraction_ratio=0.05,
    )
    assert payload["validation_result_count"] == 2
    assert payload["passed_count"] == 0
    assert payload["failed_count"] == 2

    rows = [json.loads(x) for x in out_results.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 2
    assert all(r["status"] == "failed" for r in rows)
    assert all(r["reason"] == "retraction_ratio_above_threshold" for r in rows)
