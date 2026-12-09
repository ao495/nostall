from __future__ import annotations

import json
from pathlib import Path

from no_stall.strategy_meta_report_v01 import (
    build_strategy_meta_report_from_log_v01,
    build_strategy_meta_report_v01,
    render_strategy_meta_report_markdown_v01,
    write_strategy_meta_report_outputs_v01,
)


def _row(
    *,
    version_tag: str,
    best_strategy_id: str,
    trend: str,
    stability_score: int,
    average_drift: float,
    adoption_count: int,
    reject_count: int,
) -> dict:
    return {
        "version": "strategy_history_v01",
        "timestamp": "2026-05-09T00:00:00+00:00",
        "version_tag": version_tag,
        "best_strategy_id": best_strategy_id,
        "best_trend_assessment": trend,
        "ranked_strategies_summary": [
            {
                "strategy_id": best_strategy_id,
                "trend_assessment": trend,
                "stability_score": stability_score,
                "average_drift": average_drift,
                "candidate_for_adoption_count": adoption_count,
                "reject_change_count": reject_count,
            }
        ],
    }


def test_build_strategy_meta_report_v01_summarizes_strategy_history() -> None:
    report = build_strategy_meta_report_v01(
        [
            _row(
                version_tag="resident-layer-v2.5",
                best_strategy_id="improving",
                trend="improving",
                stability_score=3,
                average_drift=0.07,
                adoption_count=3,
                reject_count=0,
            ),
            _row(
                version_tag="resident-layer-v2.6",
                best_strategy_id="stabilizing",
                trend="stabilizing",
                stability_score=2,
                average_drift=0.03,
                adoption_count=2,
                reject_count=1,
            ),
            _row(
                version_tag="resident-layer-v2.6.1",
                best_strategy_id="improving",
                trend="improving",
                stability_score=3,
                average_drift=0.04,
                adoption_count=4,
                reject_count=0,
            ),
        ]
    )
    assert report["version"] == "strategy_meta_report_v01"
    assert report["rows_used"] == 3
    assert report["best_strategy_frequency"] == {"improving": 2, "stabilizing": 1}
    assert report["stability_trend"][0]["stability_score"] == 3
    assert report["average_drift_trend"][1]["average_drift"] == 0.03
    assert report["recommendation_trend"][2]["candidate_for_adoption_count"] == 4


def test_build_strategy_meta_report_from_log_v01_reads_jsonl(tmp_path: Path) -> None:
    log_path = tmp_path / "strategy_history.jsonl"
    log_path.write_text(
        json.dumps(
            _row(
                version_tag="resident-layer-v2.6",
                best_strategy_id="improving",
                trend="improving",
                stability_score=3,
                average_drift=0.05,
                adoption_count=2,
                reject_count=0,
            ),
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    report = build_strategy_meta_report_from_log_v01(log_path)
    assert report["rows_used"] == 1
    assert report["best_strategy_frequency"] == {"improving": 1}


def test_build_strategy_meta_report_from_log_v01_handles_missing_log(tmp_path: Path) -> None:
    report = build_strategy_meta_report_from_log_v01(tmp_path / "missing.jsonl")
    assert report["rows_used"] == 0
    assert report["best_strategy_frequency"] == {}


def test_render_strategy_meta_report_markdown_v01_includes_summary() -> None:
    report = build_strategy_meta_report_v01(
        [
            _row(
                version_tag="resident-layer-v2.6",
                best_strategy_id="improving",
                trend="improving",
                stability_score=3,
                average_drift=0.05,
                adoption_count=2,
                reject_count=0,
            )
        ]
    )
    markdown = render_strategy_meta_report_markdown_v01(report)
    assert markdown.startswith("# strategy_meta_report_v01")
    assert "improving: 1" in markdown
    assert "resident-layer-v2.6 improving score=3" in markdown
    assert "avg_drift=0.05" in markdown


def test_write_strategy_meta_report_outputs_v01_only_when_paths_given(
    tmp_path: Path,
) -> None:
    report = build_strategy_meta_report_v01([])
    write_strategy_meta_report_outputs_v01(report)
    assert list(tmp_path.iterdir()) == []

    out_json = tmp_path / "strategy_meta_report.json"
    out_md = tmp_path / "strategy_meta_report.md"
    write_strategy_meta_report_outputs_v01(report, out_json=out_json, out_md=out_md)
    assert json.loads(out_json.read_text(encoding="utf-8"))["rows_used"] == 0
    assert "strategy_meta_report_v01" in out_md.read_text(encoding="utf-8")


def test_strategy_meta_report_v01_does_not_emit_deployment_or_execution_fields() -> None:
    report = build_strategy_meta_report_v01(
        [
            _row(
                version_tag="resident-layer-v2.6",
                best_strategy_id="improving",
                trend="improving",
                stability_score=3,
                average_drift=0.05,
                adoption_count=2,
                reject_count=0,
            )
        ]
    )
    assert "strategy_deployment" not in report
    assert "adoption_result" not in report
    assert "rule_update" not in report
    assert "execution_result" not in report
    assert "mutation" not in report
