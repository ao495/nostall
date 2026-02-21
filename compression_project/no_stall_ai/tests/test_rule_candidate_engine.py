from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from no_stall_ai.no_stall.research import rule_candidate_engine


def test_rule_candidate_engine_extracts_rules(tmp_path: Path) -> None:
    original_dir = rule_candidate_engine.LOG_BASE_DIR
    try:
        rule_candidate_engine.LOG_BASE_DIR = tmp_path
        day = datetime.now().strftime("%Y-%m-%d")
        path = tmp_path / f"{day}.jsonl"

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
                "scores": {"core_score": 0.78, "drift": 0.25},
                "judgement": "success",
                "input": {"audit_note": {"recommended_policy": "constraint-first", "rule_hits": ["coherence_low"]}},
                "context": {"run_stage": "self_audit_retry", "run_id": "r2", "policy_mode_requested": "constraint-first"},
            },
        ]
        path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")

        payload = rule_candidate_engine.build_rule_candidates(days=1, min_sample=2)
        assert payload["rule_count"] >= 1
        assert payload["total_failure_to_success"] == 2
        assert payload["rule_source_success_rate"] == 0.5
        top = payload["rules"][0]
        assert top["condition"]["rule_hit"] == "coherence_low"
        assert top["recommended_policy"] == "constraint-first"
        assert top["sample_size"] == 2
        assert top["impact_core_score"] > 0
        assert top["impact_drift_reduction"] > 0
        assert top["weight"] == 1.0
        assert top["weight_next"] >= 1.0
        assert top["policy_score"] > 0
    finally:
        rule_candidate_engine.LOG_BASE_DIR = original_dir


def test_rule_candidate_engine_applies_previous_weight_and_source_success(tmp_path: Path) -> None:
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

        prev_rule = tmp_path / "rule_candidate_v1.json"
        prev_rule.write_text(
            json.dumps({"rules": [{"name": "coherence_low_constraint_first_rule", "weight_next": 2.8}]}, ensure_ascii=False),
            encoding="utf-8",
        )
        reasoner_daily = tmp_path / "reasoner_daily_report.json"
        reasoner_daily.write_text(
            json.dumps({"report": {"policy_source_success_rate": {"rule_candidate_v1": 1.0}}}, ensure_ascii=False),
            encoding="utf-8",
        )

        payload = rule_candidate_engine.build_rule_candidates(
            days=1,
            min_sample=2,
            previous_rule_path=prev_rule,
            reasoner_daily_report_path=reasoner_daily,
        )
        top = payload["rules"][0]
        assert top["weight"] == 2.8
        assert top["weight_next"] <= 3.0
    finally:
        rule_candidate_engine.LOG_BASE_DIR = original_dir
