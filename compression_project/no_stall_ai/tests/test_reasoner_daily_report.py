import json
from datetime import datetime

from no_stall.minis.reasoner_core import daily_report


def test_generate_daily_report_metrics(tmp_path) -> None:
    original_dir = daily_report.LOG_DIR
    try:
        daily_report.LOG_DIR = tmp_path
        day = datetime.now().strftime("%Y-%m-%d")
        log_path = tmp_path / f"{day}.jsonl"

        records = [
            {
                "timestamp": f"{day}T10:00:00",
                "mini": "MiniReasonerCore",
                "task": "reasoner_run",
                "scores": {"core_score": 0.50, "drift": 0.40},
                "judgement": "retry",
                "input": {},
                "context": {
                    "run_stage": "initial",
                    "run_id": "r1",
                    "policy_mode_requested": "structure-first",
                },
            },
            {
                "timestamp": f"{day}T10:00:02",
                "mini": "MiniReasonerCore",
                "task": "reasoner_run",
                "scores": {"core_score": 0.80, "drift": 0.20},
                "judgement": "success",
                "input": {"audit_note": {"rule_hits": ["drift_high"]}},
                "context": {
                    "run_stage": "self_audit_retry",
                    "run_id": "r1",
                    "policy_mode_requested": "structure-first",
                    "policy_source": "rule_candidate_v1",
                },
            },
            {
                "timestamp": f"{day}T11:00:00",
                "mini": "MiniReasonerCore",
                "task": "reasoner_run",
                "scores": {"core_score": 0.75, "drift": 0.10},
                "judgement": "success",
                "input": {},
                "context": {
                    "run_stage": "initial",
                    "run_id": "r2",
                    "policy_mode_requested": "hybrid",
                    "policy_source": "none",
                },
            },
        ]
        log_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records), encoding="utf-8")

        report = daily_report.generate_daily_report(days=1)
        assert report["status"] == "ok"
        assert report["total_runs"] == 2
        assert report["retry_triggered_runs"] == 1
        assert report["policy_mode_requested_count"]["structure-first"] == 1
        assert report["policy_mode_requested_count"]["hybrid"] == 1
        assert report["policy_success_rate"]["structure-first"] == 1.0
        assert report["policy_success_rate"]["hybrid"] == 1.0
        assert report["policy_source_count"]["rule_candidate_v1"] == 1
        assert report["policy_source_count"]["none"] == 1
        assert report["policy_source_success_rate"]["rule_candidate_v1"] == 1.0
        assert report["average_core_score_after_by_source"]["rule_candidate_v1"] == 0.8
        assert report["average_core_score_before"] == 0.625
        assert report["average_core_score_after"] == 0.775
        assert report["failure_to_success_rate"] == 1.0
        assert report["retry_count_distribution"]["1"] == 1
        assert report["retry_count_distribution"]["0"] == 1
        assert report["drift_reduction_avg"] == 0.1
        assert report["reason_for_policy"]["drift_high"] == 1
    finally:
        daily_report.LOG_DIR = original_dir
