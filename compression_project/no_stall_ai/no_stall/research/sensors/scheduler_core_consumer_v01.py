from __future__ import annotations

from typing import Iterable

from no_stall.research.sensors.consume_to_scheduler_input_adapter_v01 import SchedulerInputRecord
from no_stall.research.sensors.scheduler_core_consumer_schema_v01 import SchedulerCoreConsumeRecord


SUPPORTED_TASK_TYPES = {
    "research.analyze_regression",
    "research.ceiling_probe",
}


def validate_scheduler_input(record: SchedulerInputRecord) -> list[str]:
    errors: list[str] = []
    if not record.input_id or not str(record.input_id).strip():
        errors.append("missing_input_id")
    if not record.request_id or not str(record.request_id).strip():
        errors.append("missing_request_id")
    if not record.trace_id or not str(record.trace_id).strip():
        errors.append("missing_trace_id")

    payload = record.payload if isinstance(record.payload, dict) else {}
    has_locator = any(
        isinstance(payload.get(key), str) and str(payload.get(key)).strip()
        for key in ("experiment_id", "result_path")
    )
    if not has_locator:
        errors.append("missing_target_locator")

    return errors


def should_accept_scheduler_input(
    record: SchedulerInputRecord,
    seen_request_ids: set[str] | None = None,
    seen_trace_task_pairs: set[tuple[str, str]] | None = None,
) -> tuple[bool, str, str]:
    input_id = str(record.input_id or "").strip()
    if not input_id:
        return False, "failed", "missing_input_id"

    request_id = str(record.request_id or "").strip()
    if not request_id:
        return False, "failed", "missing_request_id"

    trace_id = str(record.trace_id or "").strip()
    if not trace_id:
        return False, "failed", "missing_trace_id"

    if record.scheduler_task_type not in SUPPORTED_TASK_TYPES:
        return False, "skipped", "unsupported_task"

    if seen_request_ids is not None and request_id in seen_request_ids:
        return False, "skipped", "duplicate_request"

    trace_task = (trace_id, record.scheduler_task_type)
    if seen_trace_task_pairs is not None and trace_task in seen_trace_task_pairs:
        return False, "skipped", "duplicate_trace_task"

    errors = validate_scheduler_input(record)
    if errors:
        return False, "failed", errors[0]

    return True, "accepted", "accepted"


def consume_scheduler_input(
    record: SchedulerInputRecord,
    seen_request_ids: Iterable[str] | None = None,
    seen_trace_task_pairs: Iterable[tuple[str, str]] | None = None,
) -> SchedulerCoreConsumeRecord:
    request_set = set(seen_request_ids or [])
    trace_task_set = set(seen_trace_task_pairs or [])

    accepted, status, reason = should_accept_scheduler_input(
        record,
        seen_request_ids=request_set,
        seen_trace_task_pairs=trace_task_set,
    )

    core_consume = SchedulerCoreConsumeRecord(
        input_id=str(record.input_id or ""),
        request_id=str(record.request_id or ""),
        trace_id=record.trace_id,
        scheduler_task_type=record.scheduler_task_type,
        status=status,
        reason=reason,
        payload={
            "priority": record.priority,
            "payload": dict(record.payload or {}),
            "source_consume_id": record.source_consume_id,
        },
    )

    if accepted:
        request_set.add(str(record.request_id))
        if record.trace_id:
            trace_task_set.add((str(record.trace_id), record.scheduler_task_type))

    return core_consume


__all__ = [
    "SUPPORTED_TASK_TYPES",
    "validate_scheduler_input",
    "should_accept_scheduler_input",
    "consume_scheduler_input",
]
