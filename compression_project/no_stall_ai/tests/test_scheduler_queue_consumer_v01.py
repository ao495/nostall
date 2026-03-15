from __future__ import annotations

from pathlib import Path

from no_stall.research.sensors.scheduler_enqueue_record_schema_v01 import SchedulerEnqueueRecord
from no_stall.research.sensors.scheduler_queue_consumer_v01 import (
    consume_scheduler_queue,
    consume_scheduler_queue_record,
)
from no_stall.research.sensors.scheduler_queue_writer_v01 import (
    append_scheduler_enqueue_records,
    load_scheduler_enqueue_records,
)


def _queued_record(
    request_id: str = "req-001",
    trace_id: str = "trace-001",
    task_type: str = "research.analyze_regression",
    target_locator: dict[str, str] | None = None,
) -> SchedulerEnqueueRecord:
    return SchedulerEnqueueRecord(
        request_id=request_id,
        trace_id=trace_id,
        scheduler_task_type=task_type,
        target_locator=target_locator if target_locator is not None else {"experiment_id": "exp-001"},
        status="queued",
        reason="accepted",
    )


def test_consume_record_transitions_to_evaluated() -> None:
    record = _queued_record()
    consumed, changed = consume_scheduler_queue_record(record, consumer_id="consumer-a")
    assert changed is True
    assert consumed.status == "evaluated"
    assert consumed.reason == "accepted"
    assert consumed.consumer_id == "consumer-a"
    assert consumed.updated_at is not None


def test_consume_record_transitions_to_skipped_for_unsupported_task() -> None:
    record = _queued_record(task_type="research.unknown_task")
    consumed, changed = consume_scheduler_queue_record(record)
    assert changed is True
    assert consumed.status == "skipped"
    assert consumed.reason == "unsupported_task"


def test_consume_record_transitions_to_failed_for_missing_locator() -> None:
    record = _queued_record(target_locator={})
    consumed, changed = consume_scheduler_queue_record(record)
    assert changed is True
    assert consumed.status == "failed"
    assert consumed.reason == "missing_target_locator"


def test_terminal_status_is_not_retransitioned() -> None:
    record = _queued_record()
    record.status = "evaluated"
    record.reason = "accepted"
    consumed, changed = consume_scheduler_queue_record(record)
    assert changed is False
    assert consumed.status == "evaluated"
    assert consumed.reason == "accepted"
    assert consumed.updated_at is None


def test_dry_run_does_not_persist_updates(tmp_path: Path) -> None:
    log_path = tmp_path / "queue.ndjson"
    queued = _queued_record()
    append_scheduler_enqueue_records(log_path, [queued])

    result = consume_scheduler_queue(log_path, runtime_mode="dry-run", consumer_id="consumer-dry")
    assert result.processed_count == 1
    assert result.evaluated_count == 1

    loaded = load_scheduler_enqueue_records(log_path)
    assert len(loaded) == 1
    assert loaded[0].status == "queued"
    assert loaded[0].consumer_id is None


def test_normal_mode_persists_updates(tmp_path: Path) -> None:
    log_path = tmp_path / "queue.ndjson"
    queued = _queued_record()
    append_scheduler_enqueue_records(log_path, [queued])

    result = consume_scheduler_queue(log_path, runtime_mode="normal", consumer_id="consumer-normal")
    assert result.processed_count == 1
    assert result.evaluated_count == 1

    loaded = load_scheduler_enqueue_records(log_path)
    assert len(loaded) == 1
    assert loaded[0].status == "evaluated"
    assert loaded[0].reason == "accepted"
    assert loaded[0].consumer_id == "consumer-normal"
    assert loaded[0].updated_at is not None
