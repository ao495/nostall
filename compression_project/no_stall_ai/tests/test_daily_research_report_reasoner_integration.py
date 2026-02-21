from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.research import build_daily_research_report


def test_daily_research_report_includes_reasoner_daily(tmp_path: Path, monkeypatch) -> None:
    reasoner = {
        "report": {
            "policy_mode_requested_count": {"structure-first": 3, "hybrid": 1},
            "policy_source_count": {"rule_candidate_v1": 2, "static_rules": 2},
            "failure_to_success_rate": 0.5,
            "average_core_score_before": 0.61,
            "average_core_score_after": 0.78,
            "average_core_score_after_by_source": {"rule_candidate_v1": 0.81, "static_rules": 0.75},
            "drift_reduction_avg": 0.07,
            "reason_for_policy": {"drift_high": 2},
            "total_runs": 4,
            "retry_triggered_runs": 2,
        }
    }
    reasoner_path = tmp_path / "reasoner_daily_report.json"
    reasoner_path.write_text(json.dumps(reasoner, ensure_ascii=False), encoding="utf-8")

    out_json = tmp_path / "daily_research_report.json"
    out_html = tmp_path / "daily_research_report.html"
    out_data = tmp_path / "daily_research_report_data.json"

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_daily_research_report.py",
            "--reasoner-daily-report",
            str(reasoner_path),
            "--output-json",
            str(out_json),
            "--output-html",
            str(out_html),
            "--output-data-json",
            str(out_data),
        ],
    )

    build_daily_research_report.main()

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    reasoner_daily = payload["metrics"]["reasoner_daily"]
    assert reasoner_daily["policy_counts"]["structure-first"] == 3
    assert reasoner_daily["core_score_before_avg"] == 0.61
    assert reasoner_daily["core_score_after_avg"] == 0.78
    assert reasoner_daily["policy_source_counts"]["rule_candidate_v1"] == 2
    assert reasoner_daily["core_score_after_by_source"]["rule_candidate_v1"] == 0.81
    assert reasoner_daily["failure_to_success"] == 0.5
    assert reasoner_daily["drift_reduction_avg"] == 0.07
    assert reasoner_daily["rule_hits"]["drift_high"] == 2
