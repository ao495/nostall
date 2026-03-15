from __future__ import annotations

from datetime import datetime, timezone

from no_stall.research.sensors.scheduler_enqueue_record_schema_v01 import SchedulerEnqueueRecord
from no_stall.research.sensors.scheduler_queue_executor_adapter_v01 import (
    ACCEPTED_EXECUTOR_DECISION,
    FAILED_EXECUTOR_DECISION,
    SKIPPED_EXECUTOR_DECISION,
    adapt_queue_record_to_executor_candidate,
)


def _record(
    *,
    status: str = "evaluated",
    task_type: str = "research.analyze_regression",
    target_locator: dict[str, str] | None = None,
) -> SchedulerEnqueueRecord:
    return SchedulerEnqueueRecord(
        request_id="req-exec-001",
        trace_id="trace-exec-001",
        scheduler_task_type=task_type,
        target_locator=target_locator if target_locator is not None else {"experiment_id": "exp-exec-001"},
        status=status,
        reason="accepted" if status == "evaluated" else status,
        consumer_id="queue-consumer-v01",
        updated_at=datetime.now(timezone.utc),
    )


def test_evaluated_record_is_accepted_for_execution() -> None:
    record = _record(status="evaluated")
    decision = adapt_queue_record_to_executor_candidate(record, runtime_mode="normal")

    assert decision.decision_status == ACCEPTED_EXECUTOR_DECISION
    assert decision.reason == "accepted"
    assert decision.candidate is not None
    assert decision.candidate.request_id == record.request_id
    assert decision.candidate.runtime_mode == "normal"


def test_skipped_record_is_skipped_execution() -> None:
    record = _record(status="skipped")
    decision = adapt_queue_record_to_executor_candidate(record, runtime_mode="normal")

    assert decision.decision_status == SKIPPED_EXECUTOR_DECISION
    assert decision.reason == "queue_status_skipped"
    assert decision.candidate is None


def test_missing_locator_becomes_failed_execution_contract() -> None:
    record = _record(status="evaluated", target_locator={})
    decision = adapt_queue_record_to_executor_candidate(record, runtime_mode="normal")

    assert decision.decision_status == FAILED_EXECUTOR_DECISION
    assert decision.reason == "missing_target_locator"
    assert decision.candidate is None


def test_runtime_mode_is_reflected_on_decision_and_candidate() -> None:
    record = _record(status="evaluated")
    decision = adapt_queue_record_to_executor_candidate(record, runtime_mode="dry-run")

    assert decision.runtime_mode == "dry-run"
    assert decision.candidate is not None
    assert decision.candidate.runtime_mode == "dry-run"


def test_invalid_runtime_mode_fails_contract() -> None:
    record = _record(status="evaluated")
    decision = adapt_queue_record_to_executor_candidate(record, runtime_mode="invalid-mode")

    assert decision.decision_status == FAILED_EXECUTOR_DECISION
    assert decision.reason == "invalid_runtime_mode"
    assert decision.candidate is None
