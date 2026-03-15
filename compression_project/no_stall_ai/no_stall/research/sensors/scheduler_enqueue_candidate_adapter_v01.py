from __future__ import annotations

from typing import Iterable

from no_stall.research.sensors.scheduler_core_consumer_schema_v01 import SchedulerCoreConsumeRecord
from no_stall.research.sensors.scheduler_enqueue_candidate_schema_v01 import (
    SchedulerEnqueueCandidateRecord,
)


SUPPORTED_TASK_TYPES = {
    "research.analyze_regression",
    "research.ceiling_probe",
}


def _extract_payload(payload: object) -> dict:
    if not isinstance(payload, dict):
        return {}
    nested = payload.get("payload")
    if isinstance(nested, dict):
        return dict(nested)
    return dict(payload)


def validate_core_consume_record(record: SchedulerCoreConsumeRecord) -> list[str]:
    errors: list[str] = []

    request_id = str(record.request_id or "").strip()
    if not request_id:
        errors.append("missing_request_id")

    trace_id = str(record.trace_id or "").strip()
    if not trace_id:
        errors.append("missing_trace_id")

    payload = _extract_payload(record.payload)
    has_locator = any(
        isinstance(payload.get(key), str) and str(payload.get(key)).strip()
        for key in ("experiment_id", "result_path")
    )
    if not has_locator:
        errors.append("missing_target_locator")

    return errors


def should_accept_enqueue_candidate(
    record: SchedulerCoreConsumeRecord,
    seen_request_ids: set[str] | None = None,
    seen_trace_task_pairs: set[tuple[str, str]] | None = None,
) -> tuple[bool, str, str]:
    if record.status != "accepted":
        return False, "skipped", "core_status_not_accepted"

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

    errors = validate_core_consume_record(record)
    if errors:
        return False, "failed", errors[0]

    return True, "accepted", "accepted"


def adapt_core_consume_to_enqueue_candidate(
    record: SchedulerCoreConsumeRecord,
    seen_request_ids: Iterable[str] | None = None,
    seen_trace_task_pairs: Iterable[tuple[str, str]] | None = None,
) -> SchedulerEnqueueCandidateRecord:
    request_set = set(seen_request_ids or [])
    trace_task_set = set(seen_trace_task_pairs or [])

    accepted, status, reason = should_accept_enqueue_candidate(
        record,
        seen_request_ids=request_set,
        seen_trace_task_pairs=trace_task_set,
    )

    candidate = SchedulerEnqueueCandidateRecord(
        core_consume_id=str(record.core_consume_id or ""),
        request_id=str(record.request_id or ""),
        trace_id=record.trace_id,
        scheduler_task_type=record.scheduler_task_type,
        status=status,
        reason=reason,
        payload={
            "payload": _extract_payload(record.payload),
            "source_core_status": record.status,
            "source_reason": record.reason,
        },
    )

    if accepted:
        request_set.add(str(record.request_id))
        if record.trace_id:
            trace_task_set.add((str(record.trace_id), record.scheduler_task_type))

    return candidate


__all__ = [
    "SUPPORTED_TASK_TYPES",
    "validate_core_consume_record",
    "should_accept_enqueue_candidate",
    "adapt_core_consume_to_enqueue_candidate",
]
