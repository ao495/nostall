from __future__ import annotations

from pathlib import Path

from no_stall.research.sensors.scheduler_enqueue_record_schema_v01 import SchedulerEnqueueRecord
from no_stall.research.sensors.scheduler_queue_consumer_v01 import consume_scheduler_queue
from no_stall.research.sensors.scheduler_queue_writer_v01 import (
    append_scheduler_enqueue_record,
    load_scheduler_enqueue_records,
)


def _queued_record() -> SchedulerEnqueueRecord:
    return SchedulerEnqueueRecord(
        request_id="req-int-001",
        trace_id="trace-int-001",
        scheduler_task_type="research.analyze_regression",
        target_locator={"experiment_id": "exp-int-001"},
        status="queued",
        reason="accepted",
    )


def test_writer_to_consumer_normal_flow(tmp_path: Path) -> None:
    log_path = tmp_path / "scheduler_queue.ndjson"

    write_result = append_scheduler_enqueue_record(log_path, _queued_record())
    assert write_result.written_count == 1

    consume_result = consume_scheduler_queue(
        log_path,
        runtime_mode="normal",
        consumer_id="integration-consumer-normal",
    )
    assert consume_result.total_records == 1
    assert consume_result.processed_count == 1
    assert consume_result.evaluated_count == 1
    assert consume_result.skipped_count == 0
    assert consume_result.failed_count == 0

    loaded = load_scheduler_enqueue_records(log_path)
    assert len(loaded) == 1
    assert loaded[0].status == "evaluated"
    assert loaded[0].reason == "accepted"
    assert loaded[0].consumer_id == "integration-consumer-normal"
    assert loaded[0].updated_at is not None


def test_writer_to_consumer_dry_run_no_persist(tmp_path: Path) -> None:
    log_path = tmp_path / "scheduler_queue.ndjson"

    write_result = append_scheduler_enqueue_record(log_path, _queued_record())
    assert write_result.written_count == 1

    consume_result = consume_scheduler_queue(
        log_path,
        runtime_mode="dry-run",
        consumer_id="integration-consumer-dry",
    )
    assert consume_result.total_records == 1
    assert consume_result.processed_count == 1
    assert consume_result.evaluated_count == 1
    assert consume_result.skipped_count == 0
    assert consume_result.failed_count == 0

    loaded = load_scheduler_enqueue_records(log_path)
    assert len(loaded) == 1
    assert loaded[0].status == "queued"
    assert loaded[0].consumer_id is None
    assert loaded[0].updated_at is None
