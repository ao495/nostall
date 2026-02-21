from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

from no_stall_ai.no_stall.research import build_rule_candidate_report
from no_stall_ai.no_stall.research import rule_candidate_engine


def test_build_rule_candidate_report_outputs_files(tmp_path: Path, monkeypatch) -> None:
    original_dir = rule_candidate_engine.LOG_BASE_DIR
    try:
        rule_candidate_engine.LOG_BASE_DIR = tmp_path
        day = datetime.now().strftime("%Y-%m-%d")
        log_path = tmp_path / f"{day}.jsonl"
        rows = [
            {
                "timestamp": f"{day}T10:00:00",
                "mini": "MiniReasonerCore",
                "task": "reasoner_run",
                "scores": {"core_score": 0.50, "drift": 0.40},
                "judgement": "retry",
                "input": {},
                "context": {"run_stage": "initial", "run_id": "r1", "policy_mode_requested": "structure-first"},
            },
            {
                "timestamp": f"{day}T10:00:02",
                "mini": "MiniReasonerCore",
                "task": "reasoner_run",
                "scores": {"core_score": 0.80, "drift": 0.20},
                "judgement": "success",
                "input": {"audit_note": {"recommended_policy": "constraint-first", "rule_hits": ["coherence_low"]}},
                "context": {"run_stage": "self_audit_retry", "run_id": "r1", "policy_mode_requested": "constraint-first"},
            },
            {
                "timestamp": f"{day}T11:00:00",
                "mini": "MiniReasonerCore",
                "task": "reasoner_run",
                "scores": {"core_score": 0.45, "drift": 0.50},
                "judgement": "failure",
                "input": {},
                "context": {"run_stage": "initial", "run_id": "r2", "policy_mode_requested": "structure-first"},
            },
            {
                "timestamp": f"{day}T11:00:02",
                "mini": "MiniReasonerCore",
                "task": "reasoner_run",
                "scores": {"core_score": 0.75, "drift": 0.30},
                "judgement": "success",
                "input": {"audit_note": {"recommended_policy": "constraint-first", "rule_hits": ["coherence_low"]}},
                "context": {"run_stage": "self_audit_retry", "run_id": "r2", "policy_mode_requested": "constraint-first"},
            },
        ]
        log_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")

        out_json = tmp_path / "rule_candidate_v1.json"
        out_html = tmp_path / "rule_candidate_v1.html"
        out_data = tmp_path / "rule_candidate_v1_data.json"
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "build_rule_candidate_report.py",
                "--days",
                "1",
                "--min-sample",
                "2",
                "--output-json",
                str(out_json),
                "--output-html",
                str(out_html),
                "--output-data-json",
                str(out_data),
            ],
        )
        build_rule_candidate_report.main()

        payload = json.loads(out_json.read_text(encoding="utf-8"))
        assert payload["rule_count"] >= 1
        html = out_html.read_text(encoding="utf-8")
        assert "Rule Candidates v1" in html
        assert 'id="rule_support_chart"' in html
        assert 'id="rule_impact_chart"' in html
        assert 'id="rule_weight_chart"' in html
        top = payload["rules"][0]
        assert "weight" in top
        assert "weight_next" in top
    finally:
        rule_candidate_engine.LOG_BASE_DIR = original_dir
