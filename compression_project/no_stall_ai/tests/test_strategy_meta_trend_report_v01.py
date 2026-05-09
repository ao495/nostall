from __future__ import annotations

import json
from pathlib import Path

from no_stall.strategy_meta_trend_report_v01 import (
    build_strategy_meta_trend_report_from_log_v01,
    build_strategy_meta_trend_report_v01,
    render_strategy_meta_trend_report_markdown_v01,
    write_strategy_meta_trend_report_outputs_v01,
)


def _row(
    *,
    version_tag: str,
    assessment: str,
    dominant_strategy_id: str,
    scores: list[int],
    drift_points: list[float],
) -> dict:
    return {
        "version": "strategy_meta_history_v01",
        "timestamp": "2026-05-09T00:00:00+00:00",
        "version_tag": version_tag,
        "meta_assessment": assessment,
        "dominant_strategy_id": dominant_strategy_id,
        "stability_scores": scores,
        "average_drift_points": drift_points,
    }


def test_build_strategy_meta_trend_report_v01_summarizes_meta_history() -> None:
    report = build_strategy_meta_trend_report_v01(
        [
            _row(
                version_tag="resident-layer-v2.8",
                assessment="converging",
                dominant_strategy_id="improving",
                scores=[2, 3],
                drift_points=[0.08, 0.06],
            ),
            _row(
                version_tag="resident-layer-v2.9",
                assessment="stable",
                dominant_strategy_id="improving",
                scores=[3, 3],
                drift_points=[0.06, 0.04],
            ),
            _row(
                version_tag="resident-layer-v2.9.1",
                assessment="diverging",
                dominant_strategy_id="stabilizing",
                scores=[3, 2],
                drift_points=[0.04, 0.05],
            ),
        ]
    )
    assert report["version"] == "strategy_meta_trend_report_v01"
    assert report["rows_used"] == 3
    assert report["meta_assessment_frequency"] == {
        "converging": 1,
        "diverging": 1,
        "stable": 1,
    }
    assert report["converging_frequency_trend"][0]["present"] is True
    assert report["diverging_frequency_trend"][2]["present"] is True
    assert report["dominant_strategy_persistence"] == {
        "dominant_strategy_id": "improving",
        "persistence_count": 2,
        "persistence_ratio": 0.6667,
    }
    assert report["stability_score_trend"][0]["last_stability_score"] == 3
    assert report["long_term_drift_movement"] == {
        "movement": "decreasing",
        "first_drift": 0.06,
        "last_drift": 0.05,
    }


def test_build_strategy_meta_trend_report_from_log_v01_reads_jsonl(tmp_path: Path) -> None:
    log_path = tmp_path / "strategy_meta_history.jsonl"
    log_path.write_text(
        json.dumps(
            _row(
                version_tag="resident-layer-v2.9",
                assessment="converging",
                dominant_strategy_id="improving",
                scores=[2, 3],
                drift_points=[0.08, 0.05],
            ),
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    report = build_strategy_meta_trend_report_from_log_v01(log_path)
    assert report["rows_used"] == 1
    assert report["meta_assessment_frequency"] == {"converging": 1}


def test_build_strategy_meta_trend_report_from_log_v01_handles_missing_log(
    tmp_path: Path,
) -> None:
    report = build_strategy_meta_trend_report_from_log_v01(tmp_path / "missing.jsonl")
    assert report["rows_used"] == 0
    assert report["meta_assessment_frequency"] == {}


def test_render_strategy_meta_trend_report_markdown_v01_includes_summary() -> None:
    report = build_strategy_meta_trend_report_v01(
        [
            _row(
                version_tag="resident-layer-v2.9",
                assessment="converging",
                dominant_strategy_id="improving",
                scores=[2, 3],
                drift_points=[0.08, 0.05],
            )
        ]
    )
    markdown = render_strategy_meta_trend_report_markdown_v01(report)
    assert markdown.startswith("# strategy_meta_trend_report_v01")
    assert "converging: 1" in markdown
    assert "dominant_strategy_id: improving" in markdown
    assert "movement: insufficient_data" in markdown


def test_write_strategy_meta_trend_report_outputs_v01_only_when_paths_given(
    tmp_path: Path,
) -> None:
    report = build_strategy_meta_trend_report_v01([])
    write_strategy_meta_trend_report_outputs_v01(report)
    assert list(tmp_path.iterdir()) == []

    out_json = tmp_path / "strategy_meta_trend_report.json"
    out_md = tmp_path / "strategy_meta_trend_report.md"
    write_strategy_meta_trend_report_outputs_v01(report, out_json=out_json, out_md=out_md)
    assert json.loads(out_json.read_text(encoding="utf-8"))["rows_used"] == 0
    assert "strategy_meta_trend_report_v01" in out_md.read_text(encoding="utf-8")


def test_strategy_meta_trend_report_v01_does_not_emit_deployment_or_execution_fields() -> None:
    report = build_strategy_meta_trend_report_v01(
        [
            _row(
                version_tag="resident-layer-v2.9",
                assessment="converging",
                dominant_strategy_id="improving",
                scores=[2, 3],
                drift_points=[0.08, 0.05],
            )
        ]
    )
    assert "strategy_deployment" not in report
    assert "adoption_result" not in report
    assert "rule_update" not in report
    assert "execution_result" not in report
    assert "mutation" not in report
