from __future__ import annotations

from pathlib import Path

from no_stall.research.sensors.scheduler_enqueue_record_schema_v01 import SchedulerEnqueueRecord
from no_stall.research.sensors.scheduler_queue_writer_v01 import (
    append_scheduler_enqueue_record,
    append_scheduler_enqueue_records,
    iter_scheduler_enqueue_records,
    load_scheduler_enqueue_records,
)


def _build_valid_record(
    request_id: str = "req-001",
    trace_id: str = "trace-001",
    task_type: str = "research.analyze_regression",
) -> SchedulerEnqueueRecord:
    return SchedulerEnqueueRecord(
        request_id=request_id,
        trace_id=trace_id,
        scheduler_task_type=task_type,
        target_locator={"experiment_id": "exp-001"},
        reason="accepted",
        status="queued",
    )


def test_append_valid_record(tmp_path: Path) -> None:
    log_path = tmp_path / "scheduler_queue.ndjson"
    record = _build_valid_record()

    result = append_scheduler_enqueue_record(log_path, record)

    assert result.processed_count == 1
    assert result.written_count == 1
    assert result.skipped_duplicate_count == 0
    assert result.failed_validation_count == 0
    loaded = load_scheduler_enqueue_records(log_path)
    assert len(loaded) == 1
    assert loaded[0].request_id == "req-001"


def test_append_duplicate_record_skipped(tmp_path: Path) -> None:
    log_path = tmp_path / "scheduler_queue.ndjson"
    first = _build_valid_record(request_id="req-dup", trace_id="trace-dup")
    second = _build_valid_record(request_id="req-dup", trace_id="trace-dup")

    first_result = append_scheduler_enqueue_record(log_path, first)
    second_result = append_scheduler_enqueue_record(log_path, second)

    assert first_result.written_count == 1
    assert second_result.written_count == 0
    assert second_result.skipped_duplicate_count == 1
    assert second_result.skip_reasons.get("duplicate_at_write") == 1
    loaded = load_scheduler_enqueue_records(log_path)
    assert len(loaded) == 1


def test_append_invalid_record_failed_validation(tmp_path: Path) -> None:
    log_path = tmp_path / "scheduler_queue.ndjson"
    invalid = _build_valid_record(request_id="")

    result = append_scheduler_enqueue_record(log_path, invalid)

    assert result.processed_count == 1
    assert result.written_count == 0
    assert result.failed_validation_count == 1
    assert result.fail_reasons.get("missing_request_id") == 1
    loaded = load_scheduler_enqueue_records(log_path)
    assert loaded == []


def test_iter_and_load_records_are_schema_compatible(tmp_path: Path) -> None:
    log_path = tmp_path / "scheduler_queue.ndjson"
    records = [
        _build_valid_record(request_id="req-001", trace_id="trace-001"),
        _build_valid_record(
            request_id="req-002",
            trace_id="trace-002",
            task_type="research.ceiling_probe",
        ),
    ]

    result = append_scheduler_enqueue_records(log_path, records)
    assert result.written_count == 2

    iterated = list(iter_scheduler_enqueue_records(log_path))
    loaded = load_scheduler_enqueue_records(log_path)
    assert len(iterated) == 2
    assert len(loaded) == 2
    assert [x.request_id for x in loaded] == ["req-001", "req-002"]
    assert [x.scheduler_task_type for x in loaded] == [
        "research.analyze_regression",
        "research.ceiling_probe",
    ]
