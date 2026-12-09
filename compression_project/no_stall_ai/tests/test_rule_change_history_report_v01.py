from __future__ import annotations

import json
from pathlib import Path

from no_stall.rule_change_history_report_v01 import (
    build_rule_change_history_report_from_log_v01,
    build_rule_change_history_report_v01,
    render_rule_change_history_report_markdown_v01,
    write_rule_change_history_report_outputs_v01,
)


def _row(
    *,
    version_tag: str,
    recommendation: str,
    assessment: str,
    drift_rate: float,
    changed_count: int,
    rows_used: int = 10,
) -> dict:
    return {
        "version": "rule_change_history_v01",
        "timestamp": "2026-05-09T00:00:00+00:00",
        "version_tag": version_tag,
        "drift_summary": {
            "rows_used": rows_used,
            "changed_count": changed_count,
            "decision_drift_rate": drift_rate,
        },
        "evaluation": {"drift_assessment": assessment},
        "recommendation": {"recommendation": recommendation},
        "changed_rows_summary": [],
    }


def test_build_rule_change_history_report_v01_summarizes_history() -> None:
    report = build_rule_change_history_report_v01(
        [
            _row(
                version_tag="resident-layer-v2.2.1",
                recommendation="review_more",
                assessment="review",
                drift_rate=0.1,
                changed_count=1,
            ),
            _row(
                version_tag="resident-layer-v2.3",
                recommendation="candidate_for_adoption",
                assessment="safe",
                drift_rate=0.02,
                changed_count=1,
                rows_used=50,
            ),
            _row(
                version_tag="resident-layer-v2.3",
                recommendation="reject_change",
                assessment="risky",
                drift_rate=0.4,
                changed_count=4,
            ),
        ]
    )
    assert report["version"] == "rule_change_history_report_v01"
    assert report["rows_used"] == 3
    assert report["recommendation_frequency"] == {
        "candidate_for_adoption": 1,
        "reject_change": 1,
        "review_more": 1,
    }
    assert report["drift_assessment_frequency"] == {
        "review": 1,
        "risky": 1,
        "safe": 1,
    }
    assert report["drift_trend"][0]["decision_drift_rate"] == 0.1
    assert report["version_comparison"]["resident-layer-v2.3"] == {
        "count": 2,
        "average_decision_drift_rate": 0.21,
        "recommendation_frequency": {
            "candidate_for_adoption": 1,
            "reject_change": 1,
        },
        "drift_assessment_frequency": {
            "risky": 1,
            "safe": 1,
        },
    }


def test_build_rule_change_history_report_from_log_v01_reads_jsonl(tmp_path: Path) -> None:
    log_path = tmp_path / "rule_change_history.jsonl"
    log_path.write_text(
        json.dumps(
            _row(
                version_tag="resident-layer-v2.3",
                recommendation="review_more",
                assessment="review",
                drift_rate=0.1,
                changed_count=1,
            ),
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    report = build_rule_change_history_report_from_log_v01(log_path)
    assert report["rows_used"] == 1
    assert report["recommendation_frequency"] == {"review_more": 1}


def test_build_rule_change_history_report_from_log_v01_handles_missing_log(
    tmp_path: Path,
) -> None:
    report = build_rule_change_history_report_from_log_v01(tmp_path / "missing.jsonl")
    assert report["rows_used"] == 0
    assert report["recommendation_frequency"] == {}


def test_render_rule_change_history_report_markdown_v01_includes_summary() -> None:
    report = build_rule_change_history_report_v01(
        [
            _row(
                version_tag="resident-layer-v2.3",
                recommendation="review_more",
                assessment="review",
                drift_rate=0.1,
                changed_count=1,
            )
        ]
    )
    markdown = render_rule_change_history_report_markdown_v01(report)
    assert markdown.startswith("# rule_change_history_report_v01")
    assert "review_more: 1" in markdown
    assert "review: 1" in markdown
    assert "resident-layer-v2.3 rate=0.1 changed=1/10" in markdown


def test_write_rule_change_history_report_outputs_v01_only_when_paths_given(
    tmp_path: Path,
) -> None:
    report = build_rule_change_history_report_v01([])
    write_rule_change_history_report_outputs_v01(report)
    assert list(tmp_path.iterdir()) == []

    out_json = tmp_path / "history_report.json"
    out_md = tmp_path / "history_report.md"
    write_rule_change_history_report_outputs_v01(report, out_json=out_json, out_md=out_md)
    assert json.loads(out_json.read_text(encoding="utf-8"))["rows_used"] == 0
    assert "rule_change_history_report_v01" in out_md.read_text(encoding="utf-8")


def test_rule_change_history_report_v01_does_not_emit_adoption_or_execution_fields() -> None:
    report = build_rule_change_history_report_v01(
        [
            _row(
                version_tag="resident-layer-v2.3",
                recommendation="candidate_for_adoption",
                assessment="safe",
                drift_rate=0.01,
                changed_count=1,
            )
        ]
    )
    assert "rule_update" not in report
    assert "adoption_result" not in report
    assert "execution_result" not in report
    assert "mutation" not in report
