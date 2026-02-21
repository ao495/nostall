import json

from no_stall.minis.reasoner_core.pipeline import run_and_log
from no_stall.minis.reasoning_log_mini import log_core


def test_run_and_log_writes_core_score_and_judgement(tmp_path) -> None:
    original_dir = log_core.LOG_DIR
    try:
        log_core.LOG_DIR = tmp_path
        payload = {
            "task": "要件を構造化して最適な結論を返す",
            "constraints": {"required": ["再現性"], "priority": ["安全性"]},
            "context": {"subject": "NoStall", "history": ["prev"]},
            "meta": {"max_attempts": 3, "policy_mode": "auto"},
        }

        result = run_and_log(payload)
        assert "result" in result
        assert result["log"]["status"] == "ok"
        assert result["log"]["logged"] is True

        files = list(tmp_path.glob("*.jsonl"))
        assert files, "reasoning log file should be created"
        last_line = files[0].read_text(encoding="utf-8").strip().splitlines()[-1]
        record = json.loads(last_line)

        assert record["mini"] == "MiniReasonerCore"
        assert record["task"] == "reasoner_run"
        assert isinstance(record.get("reasoning_trace"), list)
        assert "scores" in record
        assert "core_score" in record["scores"]
        assert record.get("judgement") in {"success", "retry", "failure"}
        assert record.get("reasoner_version") == "v1.0"
    finally:
        log_core.LOG_DIR = original_dir


def test_run_and_log_triggers_self_audit_retry_on_failure(tmp_path) -> None:
    original_dir = log_core.LOG_DIR
    try:
        log_core.LOG_DIR = tmp_path
        payload = {
            "task": "長期文脈で推論する",
            "constraints": {"required": ["厳密性"], "forbidden": ["推測", "曖昧回答", "冗長回答"]},
            "context": {
                "subject": "NoStall",
                "previous_structured": {"very": {"different": ["tokens", "for", "drift", "max"]}},
            },
            "meta": {"max_attempts": 1, "policy_mode": "structure-first"},
        }

        result = run_and_log(payload)
        assert "self_audit" in result
        assert "initial" in result
        assert result["initial"]["log"]["judgement"] in {"failure", "retry"}
        assert result["self_audit"]["strategy"] == "minimal_self_audit_v1"
        assert result["self_audit"]["recommended_policy"] in {
            "structure-first",
            "exploration",
            "safety-first",
            "constraint-first",
            "hybrid",
        }
        assert result["result"]["meta"]["policy_mode_requested"] == result["self_audit"]["recommended_policy"]
        assert result["log"]["judgement"] in {"success", "retry", "failure"}

        files = list(tmp_path.glob("*.jsonl"))
        assert files
        lines = files[0].read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) >= 2  # initial + retry
        retry_record = json.loads(lines[-1])
        assert retry_record.get("context", {}).get("policy_source") in {"rule_candidate_v1", "static_rules"}
    finally:
        log_core.LOG_DIR = original_dir
