from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


schema_version = "0.1.0"

ALLOWED_QUEUE_RECORD_STATUSES = {
    "queued",
    "evaluated",
    "skipped",
    "failed",
}

ALLOWED_RESULT_STATUSES = {
    "accepted",
    "skipped",
    "failed",
}

ALLOWED_SKIP_REASONS = {
    "unsupported_task",
    "duplicate_request",
    "duplicate_trace_task",
    "duplicate_at_write",
}

ALLOWED_FAIL_REASONS = {
    "missing_request_id",
    "missing_trace_id",
    "missing_target_locator",
}

ALLOWED_QUEUE_TASK_TYPES = {
    "research.analyze_regression",
    "research.ceiling_probe",
}

ALLOWED_RUNTIME_MODES = {
    "normal",
    "dry-run",
    "replay",
}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


def _normalize_queue_status(status: str) -> str:
    if status in ALLOWED_QUEUE_RECORD_STATUSES:
        return status
    return "failed"


def _normalize_result_status(status: str) -> str:
    if status in ALLOWED_RESULT_STATUSES:
        return status
    return "failed"


def _is_non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _has_target_locator(locator: Any) -> bool:
    if not isinstance(locator, dict):
        return False
    return _is_non_empty_string(locator.get("experiment_id")) or _is_non_empty_string(
        locator.get("result_path")
    )


@dataclass
class SchedulerEnqueueRecord:
    request_id: str
    trace_id: str
    scheduler_task_type: str
    target_locator: dict[str, Any]
    reason: str
    queue_record_id: str = field(default_factory=lambda: str(uuid4()))
    enqueue_candidate_id: str = ""
    core_consume_id: str = ""
    status: str = "queued"
    source_stage: str = "enqueue_candidate"
    payload_version: str = schema_version
    enqueued_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime | None = None
    consumer_id: str | None = None
    priority: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "queue_record_id": self.queue_record_id,
            "enqueue_candidate_id": self.enqueue_candidate_id,
            "core_consume_id": self.core_consume_id,
            "request_id": self.request_id,
            "trace_id": self.trace_id,
            "scheduler_task_type": self.scheduler_task_type,
            "target_locator": dict(self.target_locator),
            "status": _normalize_queue_status(self.status),
            "reason": self.reason,
            "source_stage": self.source_stage,
            "payload_version": self.payload_version,
            "enqueued_at": self.enqueued_at.isoformat(),
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "consumer_id": self.consumer_id,
            "priority": self.priority,
            "payload": dict(self.payload),
            "meta": dict(self.meta),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SchedulerEnqueueRecord":
        return cls(
            request_id=str(data.get("request_id", "")),
            trace_id=str(data.get("trace_id", "")),
            scheduler_task_type=str(data.get("scheduler_task_type", "")),
            target_locator=dict(data.get("target_locator") or {}),
            reason=str(data.get("reason", "")),
            queue_record_id=str(data.get("queue_record_id", uuid4())),
            enqueue_candidate_id=str(data.get("enqueue_candidate_id", "")),
            core_consume_id=str(data.get("core_consume_id", "")),
            status=_normalize_queue_status(str(data.get("status", "failed"))),
            source_stage=str(data.get("source_stage", "enqueue_candidate")),
            payload_version=str(data.get("payload_version", schema_version)),
            enqueued_at=_parse_timestamp(str(data.get("enqueued_at", _utc_now().isoformat()))),
            updated_at=(
                _parse_timestamp(str(data.get("updated_at")))
                if data.get("updated_at")
                else None
            ),
            consumer_id=data.get("consumer_id"),
            priority=data.get("priority"),
            payload=dict(data.get("payload") or {}),
            meta=dict(data.get("meta") or {}),
        )


@dataclass
class SchedulerEnqueueResultRecord:
    status: str
    reason: str
    enqueued: bool
    input_id: str | None = None
    request_id: str | None = None
    trace_id: str | None = None
    scheduler_task_type: str | None = None
    created_at: datetime = field(default_factory=_utc_now)
    core_consume_id: str | None = None
    enqueue_candidate_id: str | None = None
    payload_version: str = schema_version

    def to_dict(self) -> dict[str, Any]:
        return {
            "input_id": self.input_id,
            "request_id": self.request_id,
            "trace_id": self.trace_id,
            "scheduler_task_type": self.scheduler_task_type,
            "status": _normalize_result_status(self.status),
            "reason": self.reason,
            "enqueued": bool(self.enqueued),
            "created_at": self.created_at.isoformat(),
            "core_consume_id": self.core_consume_id,
            "enqueue_candidate_id": self.enqueue_candidate_id,
            "payload_version": self.payload_version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SchedulerEnqueueResultRecord":
        return cls(
            status=_normalize_result_status(str(data.get("status", "failed"))),
            reason=str(data.get("reason", "")),
            enqueued=bool(data.get("enqueued", False)),
            input_id=data.get("input_id"),
            request_id=data.get("request_id"),
            trace_id=data.get("trace_id"),
            scheduler_task_type=data.get("scheduler_task_type"),
            created_at=_parse_timestamp(str(data.get("created_at", _utc_now().isoformat()))),
            core_consume_id=data.get("core_consume_id"),
            enqueue_candidate_id=data.get("enqueue_candidate_id"),
            payload_version=str(data.get("payload_version", schema_version)),
        )


@dataclass
class SchedulerEnqueueSummary:
    run_id: str
    processed: int
    accepted: int
    skipped: int
    failed: int
    written_queue_count: int
    loaded_queue_count: int
    skip_reasons: dict[str, int] = field(default_factory=dict)
    fail_reasons: dict[str, int] = field(default_factory=dict)
    queued_task_types: list[str] = field(default_factory=list)
    flow_version: str = "enqueue_flow_v01"
    runtime_mode: str = "normal"
    created_at: datetime = field(default_factory=_utc_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "flow_version": self.flow_version,
            "processed": int(self.processed),
            "accepted": int(self.accepted),
            "skipped": int(self.skipped),
            "failed": int(self.failed),
            "written_queue_count": int(self.written_queue_count),
            "loaded_queue_count": int(self.loaded_queue_count),
            "skip_reasons": dict(self.skip_reasons),
            "fail_reasons": dict(self.fail_reasons),
            "queued_task_types": list(self.queued_task_types),
            "runtime_mode": self.runtime_mode,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SchedulerEnqueueSummary":
        return cls(
            run_id=str(data.get("run_id", "")),
            flow_version=str(data.get("flow_version", "enqueue_flow_v01")),
            processed=int(data.get("processed", 0)),
            accepted=int(data.get("accepted", 0)),
            skipped=int(data.get("skipped", 0)),
            failed=int(data.get("failed", 0)),
            written_queue_count=int(data.get("written_queue_count", 0)),
            loaded_queue_count=int(data.get("loaded_queue_count", 0)),
            skip_reasons=dict(data.get("skip_reasons") or {}),
            fail_reasons=dict(data.get("fail_reasons") or {}),
            queued_task_types=list(data.get("queued_task_types") or []),
            runtime_mode=str(data.get("runtime_mode", "normal")),
            created_at=_parse_timestamp(str(data.get("created_at", _utc_now().isoformat()))),
        )


def make_uniqueness_key(record: SchedulerEnqueueRecord) -> str:
    return f"{record.request_id}::{record.trace_id}::{record.scheduler_task_type}"


def validate_enqueue_record(record: SchedulerEnqueueRecord) -> list[str]:
    errors: list[str] = []
    if not _is_non_empty_string(record.request_id):
        errors.append("missing_request_id")
    if not _is_non_empty_string(record.trace_id):
        errors.append("missing_trace_id")
    if not _is_non_empty_string(record.payload_version):
        errors.append("missing_payload_version")
    if not _is_non_empty_string(record.scheduler_task_type):
        errors.append("missing_scheduler_task_type")
    elif record.scheduler_task_type not in ALLOWED_QUEUE_TASK_TYPES:
        errors.append("unsupported_task")
    if record.status not in ALLOWED_QUEUE_RECORD_STATUSES:
        errors.append("invalid_queue_status")
    if not _has_target_locator(record.target_locator):
        errors.append("missing_target_locator")
    return errors


def validate_enqueue_result(record: SchedulerEnqueueResultRecord) -> list[str]:
    errors: list[str] = []
    if record.status not in ALLOWED_RESULT_STATUSES:
        errors.append("invalid_result_status")
    if not _is_non_empty_string(record.payload_version):
        errors.append("missing_payload_version")
    if record.status == "skipped" and record.reason not in ALLOWED_SKIP_REASONS:
        errors.append("invalid_skip_reason")
    if record.status == "failed" and record.reason not in ALLOWED_FAIL_REASONS:
        errors.append("invalid_fail_reason")
    return errors


def validate_enqueue_summary(summary: SchedulerEnqueueSummary) -> list[str]:
    errors: list[str] = []
    if not _is_non_empty_string(summary.run_id):
        errors.append("missing_run_id")
    if not _is_non_empty_string(summary.flow_version):
        errors.append("missing_flow_version")
    if summary.runtime_mode not in ALLOWED_RUNTIME_MODES:
        errors.append("invalid_runtime_mode")
    if summary.processed != (summary.accepted + summary.skipped + summary.failed):
        errors.append("inconsistent_counts")
    if summary.written_queue_count != summary.loaded_queue_count:
        errors.append("inconsistent_queue_io_counts")
    if summary.accepted < summary.written_queue_count:
        errors.append("accepted_less_than_written")
    return errors


__all__ = [
    "schema_version",
    "ALLOWED_QUEUE_RECORD_STATUSES",
    "ALLOWED_RESULT_STATUSES",
    "ALLOWED_SKIP_REASONS",
    "ALLOWED_FAIL_REASONS",
    "ALLOWED_QUEUE_TASK_TYPES",
    "ALLOWED_RUNTIME_MODES",
    "SchedulerEnqueueRecord",
    "SchedulerEnqueueResultRecord",
    "SchedulerEnqueueSummary",
    "make_uniqueness_key",
    "validate_enqueue_record",
    "validate_enqueue_result",
    "validate_enqueue_summary",
]
