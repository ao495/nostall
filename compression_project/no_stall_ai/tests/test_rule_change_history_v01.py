from __future__ import annotations

import json
from pathlib import Path

from no_stall.rule_change_history_v01 import (
    build_rule_change_history_row_v01,
    write_rule_change_history_entry_v01,
)


def _review_report() -> dict:
    return {
        "version": "rule_change_review_report_v01",
        "source": "logs/decision_audit_log_v01.jsonl",
        "drift_summary": {
            "rows_used": 10,
            "changed_count": 1,
            "decision_drift_rate": 0.1,
            "decision_delta": {"allow->hold": 1},
        },
        "changed_rows_summary": [
            {
                "previous_decision": "allow",
                "current_decision": "hold",
                "decision_changed": True,
            }
        ],
        "evaluation": {
            "safe_rule_change": False,
            "drift_assessment": "review",
            "evaluation_reason": "decision_drift_rate=0.1 requires review",
        },
        "recommendation": {
            "recommendation": "review_more",
            "recommendation_reason": "drift assessment requires more review",
        },
    }


def test_build_rule_change_history_row_v01_has_minimal_contract() -> None:
    row = build_rule_change_history_row_v01(
        review_report=_review_report(),
        version_tag="resident-layer-v2.2.1",
        timestamp="2026-05-09T00:00:00+00:00",
    )
    assert row == {
        "version": "rule_change_history_v01",
        "timestamp": "2026-05-09T00:00:00+00:00",
        "version_tag": "resident-layer-v2.2.1",
        "source": "logs/decision_audit_log_v01.jsonl",
        "drift_summary": {
            "rows_used": 10,
            "changed_count": 1,
            "decision_drift_rate": 0.1,
            "decision_delta": {"allow->hold": 1},
        },
        "evaluation": {
            "safe_rule_change": False,
            "drift_assessment": "review",
            "evaluation_reason": "decision_drift_rate=0.1 requires review",
        },
        "recommendation": {
            "recommendation": "review_more",
            "recommendation_reason": "drift assessment requires more review",
        },
        "changed_rows_summary": [
            {
                "previous_decision": "allow",
                "current_decision": "hold",
                "decision_changed": True,
            }
        ],
    }


def test_write_rule_change_history_entry_v01_appends_jsonl(tmp_path: Path) -> None:
    log_path = tmp_path / "rule_change_history.jsonl"
    write_rule_change_history_entry_v01(
        review_report=_review_report(),
        version_tag="resident-layer-v2.2.1",
        log_path=log_path,
        timestamp="2026-05-09T00:00:00+00:00",
    )
    write_rule_change_history_entry_v01(
        review_report={
            **_review_report(),
            "recommendation": {"recommendation": "candidate_for_adoption"},
        },
        version_tag="resident-layer-v2.2.2",
        log_path=log_path,
        timestamp="2026-05-09T00:01:00+00:00",
    )
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["recommendation"]["recommendation"] == "review_more"
    assert json.loads(lines[1])["version_tag"] == "resident-layer-v2.2.2"


def test_rule_change_history_v01_records_review_without_adoption_or_execution() -> None:
    row = build_rule_change_history_row_v01(
        review_report=_review_report(),
        version_tag="resident-layer-v2.2.1",
        timestamp="2026-05-09T00:00:00+00:00",
    )
    assert "rule_update" not in row
    assert "adoption_result" not in row
    assert "execution_result" not in row
    assert "mutation" not in row
