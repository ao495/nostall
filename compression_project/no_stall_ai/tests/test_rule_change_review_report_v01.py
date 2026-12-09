from __future__ import annotations

import json
from pathlib import Path

from no_stall.rule_change_review_report_v01 import (
    build_changed_rows_summary_v01,
    build_rule_change_review_report_v01,
    render_rule_change_review_report_markdown_v01,
    write_rule_change_review_report_outputs_v01,
)


def _replay_report() -> dict:
    return {
        "version": "gate_replay_report_v01",
        "source": "logs/decision_audit_log_v01.jsonl",
        "rows_used": 10,
        "changed_count": 1,
        "decision_drift_rate": 0.1,
        "decision_delta": {"allow->hold": 1},
        "changed_rows": [
            {
                "previous_decision": "allow",
                "current_decision": "hold",
                "decision_changed": True,
                "signals": {"confidence": "low"},
            }
        ],
    }


def _evaluator_result() -> dict:
    return {
        "version": "rule_change_evaluator_v01",
        "safe_rule_change": False,
        "drift_assessment": "review",
        "decision_drift_rate": 0.1,
        "evaluation_reason": "decision_drift_rate=0.1 requires review",
        "thresholds": {"safe_below": 0.05, "risky_above": 0.3},
    }


def _recommendation_result() -> dict:
    return {
        "version": "rule_change_recommendation_v01",
        "recommendation": "review_more",
        "recommendation_reason": "drift assessment requires more review before adoption",
    }


def test_build_rule_change_review_report_v01_combines_inputs() -> None:
    report = build_rule_change_review_report_v01(
        replay_report=_replay_report(),
        evaluator_result=_evaluator_result(),
        recommendation_result=_recommendation_result(),
    )
    assert report["version"] == "rule_change_review_report_v01"
    assert report["drift_summary"]["decision_drift_rate"] == 0.1
    assert report["evaluation"]["drift_assessment"] == "review"
    assert report["recommendation"]["recommendation"] == "review_more"
    assert report["changed_rows_summary"] == [
        {
            "previous_decision": "allow",
            "current_decision": "hold",
            "decision_changed": True,
        }
    ]


def test_build_changed_rows_summary_v01_ignores_invalid_rows() -> None:
    summary = build_changed_rows_summary_v01(
        {
            "changed_rows": [
                {"previous_decision": "allow", "current_decision": "hold"},
                "invalid",
            ]
        }
    )
    assert summary == [
        {
            "previous_decision": "allow",
            "current_decision": "hold",
            "decision_changed": False,
        }
    ]


def test_render_rule_change_review_report_markdown_v01_includes_human_summary() -> None:
    report = build_rule_change_review_report_v01(
        replay_report=_replay_report(),
        evaluator_result=_evaluator_result(),
        recommendation_result=_recommendation_result(),
    )
    markdown = render_rule_change_review_report_markdown_v01(report)
    assert markdown.startswith("# rule_change_review_report_v01")
    assert "recommendation: review_more" in markdown
    assert "decision_drift_rate: 0.1" in markdown
    assert "allow->hold: 1" in markdown
    assert "allow -> hold" in markdown


def test_write_rule_change_review_report_outputs_v01_only_when_paths_given(
    tmp_path: Path,
) -> None:
    report = build_rule_change_review_report_v01(
        replay_report=_replay_report(),
        evaluator_result=_evaluator_result(),
        recommendation_result=_recommendation_result(),
    )
    write_rule_change_review_report_outputs_v01(report)
    assert list(tmp_path.iterdir()) == []

    out_json = tmp_path / "review.json"
    out_md = tmp_path / "review.md"
    write_rule_change_review_report_outputs_v01(report, out_json=out_json, out_md=out_md)
    assert json.loads(out_json.read_text(encoding="utf-8"))["version"] == (
        "rule_change_review_report_v01"
    )
    assert "rule_change_review_report_v01" in out_md.read_text(encoding="utf-8")


def test_rule_change_review_report_v01_does_not_emit_update_or_execution_fields() -> None:
    report = build_rule_change_review_report_v01(
        replay_report=_replay_report(),
        evaluator_result=_evaluator_result(),
        recommendation_result=_recommendation_result(),
    )
    assert "rule_update" not in report
    assert "execution_result" not in report
    assert "mutation" not in report
