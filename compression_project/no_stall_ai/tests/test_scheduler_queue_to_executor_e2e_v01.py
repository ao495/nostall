from __future__ import annotations

from no_stall.research.sensors.scheduler_enqueue_record_schema_v01 import SchedulerEnqueueRecord
from no_stall.research.sensors.scheduler_queue_consumer_v01 import (
    consume_scheduler_queue,
    consume_scheduler_queue_record,
)
from no_stall.research.sensors.scheduler_queue_executor_adapter_v01 import (
    ACCEPTED_EXECUTOR_DECISION,
    adapt_queue_record_to_executor_candidate,
)
from no_stall.research.sensors.scheduler_queue_executor_v01 import (
    EXECUTED_STATUS,
    SKIPPED_EXECUTION_STATUS,
    execute_scheduler_queue_candidate,
    validate_execution_result,
)
from no_stall.research.sensors.scheduler_queue_writer_v01 import (
    append_scheduler_enqueue_records,
    load_scheduler_enqueue_records,
)


def _queued_record() -> SchedulerEnqueueRecord:
    return SchedulerEnqueueRecord(
        request_id="req-e2e-001",
        trace_id="trace-e2e-001",
        scheduler_task_type="research.analyze_regression",
        target_locator={"experiment_id": "exp-e2e-001"},
        status="queued",
        reason="accepted",
    )


def test_queue_to_executor_e2e_normal(tmp_path) -> None:
    queue_path = tmp_path / "scheduler_queue.ndjson"
    seed = _queued_record()
    write_result = append_scheduler_enqueue_records(queue_path, [seed])
    assert write_result.written_count == 1

    consume_result = consume_scheduler_queue(
        queue_path,
        runtime_mode="normal",
        consumer_id="queue-consumer-e2e-v01",
    )
    assert consume_result.processed_count == 1
    assert consume_result.evaluated_count == 1
    assert consume_result.skipped_count == 0
    assert consume_result.failed_count == 0

    records = load_scheduler_enqueue_records(queue_path)
    assert len(records) == 1
    terminal = records[0]
    assert terminal.status == "evaluated"
    assert terminal.consumer_id == "queue-consumer-e2e-v01"
    assert terminal.updated_at is not None

    decision = adapt_queue_record_to_executor_candidate(terminal, runtime_mode="normal")
    assert decision.decision_status == ACCEPTED_EXECUTOR_DECISION
    assert decision.candidate is not None

    result = execute_scheduler_queue_candidate(decision.candidate, runtime_mode="normal")
    assert result.status == EXECUTED_STATUS
    assert result.reason == "executed"
    assert result.runtime_mode == "normal"
    assert result.result_locator is not None
    assert result.result_locator.get("experiment_id") == "exp-e2e-001"
    assert validate_execution_result(result) == []


def test_queue_to_executor_e2e_dry_run_non_persistent(tmp_path) -> None:
    queue_path = tmp_path / "scheduler_queue.ndjson"
    seed = _queued_record()
    write_result = append_scheduler_enqueue_records(queue_path, [seed])
    assert write_result.written_count == 1

    consume_result = consume_scheduler_queue(
        queue_path,
        runtime_mode="dry-run",
        consumer_id="queue-consumer-e2e-v01",
    )
    assert consume_result.processed_count == 1
    assert consume_result.evaluated_count == 1
    assert consume_result.skipped_count == 0
    assert consume_result.failed_count == 0

    records = load_scheduler_enqueue_records(queue_path)
    assert len(records) == 1
    persisted = records[0]
    assert persisted.status == "queued"
    assert persisted.updated_at is None
    assert persisted.consumer_id is None

    transitioned, changed = consume_scheduler_queue_record(
        persisted,
        runtime_mode="dry-run",
        consumer_id="queue-consumer-e2e-v01",
    )
    assert changed is True
    assert transitioned.status == "evaluated"

    decision = adapt_queue_record_to_executor_candidate(transitioned, runtime_mode="dry-run")
    assert decision.decision_status == ACCEPTED_EXECUTOR_DECISION
    assert decision.candidate is not None

    result = execute_scheduler_queue_candidate(decision.candidate, runtime_mode="dry-run")
    assert result.status == SKIPPED_EXECUTION_STATUS
    assert result.reason == "non_persistent_mode"
    assert result.runtime_mode == "dry-run"
    assert result.result_locator is None
    assert validate_execution_result(result) == []
