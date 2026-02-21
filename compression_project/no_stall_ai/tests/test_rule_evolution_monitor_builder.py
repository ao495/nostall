from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.research import build_rule_evolution_monitor


def test_build_rule_evolution_monitor_outputs_files(tmp_path: Path, monkeypatch) -> None:
    rule_json = tmp_path / "rule_candidate_v1.json"
    reasoner_json = tmp_path / "reasoner_daily_report.json"
    history_jsonl = tmp_path / "rule_weight_history.jsonl"
    out_json = tmp_path / "rule_evolution_monitor.json"
    out_html = tmp_path / "rule_evolution_monitor.html"
    out_data = tmp_path / "rule_evolution_monitor_data.json"
    merge_json = tmp_path / "rule_merge_candidates_v1.json"

    rule_json.write_text(
        json.dumps(
            {
                "generated_utc": "2026-02-18T01:00:00Z",
                "rule_source_success_rate": 0.7,
                "total_failure_to_success": 5,
                "rule_count": 2,
                "rules": [
                    {
                        "name": "coherence_low_constraint_first_rule",
                        "condition": {"rule_hit": "coherence_low"},
                        "recommended_policy": "constraint-first",
                        "weight": 1.2,
                        "weight_next": 1.4,
                        "policy_score": 0.19,
                        "support": 0.5,
                        "confidence": 0.7,
                        "impact_core_score": 0.15,
                        "impact_drift_reduction": 0.08,
                        "sample_size": 10,
                    },
                    {
                        "name": "drift_high_structure_first_rule",
                        "condition": {"rule_hit": "drift_high"},
                        "recommended_policy": "structure-first",
                        "weight": 1.0,
                        "weight_next": 1.1,
                        "policy_score": 0.12,
                        "support": 0.3,
                        "confidence": 0.6,
                        "impact_core_score": 0.1,
                        "impact_drift_reduction": 0.1,
                        "sample_size": 8,
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    reasoner_json.write_text(
        json.dumps(
            {
                "report": {
                    "total_runs": 20,
                    "retry_triggered_runs": 8,
                    "failure_to_success_rate": 0.6,
                    "policy_source_count": {"rule_candidate_v1": 12, "static_rules": 8},
                }
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_rule_evolution_monitor.py",
            "--rule-candidate-json",
            str(rule_json),
            "--reasoner-daily-report",
            str(reasoner_json),
            "--history-jsonl",
            str(history_jsonl),
            "--output-json",
            str(out_json),
            "--output-html",
            str(out_html),
            "--output-data-json",
            str(out_data),
            "--merge-candidates-json",
            str(merge_json),
        ],
    )
    build_rule_evolution_monitor.main()

    assert out_json.exists()
    assert out_html.exists()
    assert out_data.exists()
    assert merge_json.exists()
    assert history_jsonl.exists()

    html = out_html.read_text(encoding="utf-8")
    assert "Rule Evolution Monitor" in html
    assert 'id="weight_chart"' in html
    assert 'id="source_chart"' in html

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["latest_rule_count"] == 2
    assert payload["merge_candidate_count"] >= 1
