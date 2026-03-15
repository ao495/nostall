from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from no_stall.research.sensors.execution_request_consumer_schema_v01 import ExecutionConsumeRecord


SUPPORTED_TASK_TYPES = {
    "research.analyze_regression",
    "research.ceiling_probe",
}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class SchedulerInputRecord:
    scheduler_task_type: str
    priority: str
    payload: dict[str, Any]
    request_id: str
    source_consume_id: str
    trace_id: str | None = None
    input_id: str = field(default_factory=lambda: str(uuid4()))
    created_at: datetime = field(default_factory=_utc_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "input_id": self.input_id,
            "request_id": self.request_id,
            "source_consume_id": self.source_consume_id,
            "trace_id": self.trace_id,
            "scheduler_task_type": self.scheduler_task_type,
            "priority": self.priority,
            "payload": dict(self.payload),
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class SchedulerInputAdaptResult:
    status: str
    scheduler_input: SchedulerInputRecord | None
    errors: list[str] = field(default_factory=list)


def _extract_payload(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        return {}
    nested_payload = payload.get("payload")
    if isinstance(nested_payload, dict):
        return dict(nested_payload)
    return dict(payload)


def validate_consume_record(record: ExecutionConsumeRecord) -> list[str]:
    errors: list[str] = []
    if not record.request_id or not str(record.request_id).strip():
        errors.append("missing_request_id")
    if not record.trace_id or not str(record.trace_id).strip():
        errors.append("missing_trace_id")

    payload = _extract_payload(record.payload)
    has_locator = any(
        isinstance(payload.get(key), str) and str(payload.get(key)).strip()
        for key in ("experiment_id", "result_path")
    )
    if not has_locator:
        errors.append("missing_target_locator")
    return errors


def build_scheduler_input(record: ExecutionConsumeRecord) -> SchedulerInputRecord:
    root_payload = record.payload if isinstance(record.payload, dict) else {}
    priority = str(root_payload.get("priority") or "medium")
    payload = _extract_payload(root_payload)
    return SchedulerInputRecord(
        scheduler_task_type=record.scheduler_task_type,
        priority=priority,
        payload=payload,
        request_id=record.request_id,
        source_consume_id=record.consume_id,
        trace_id=record.trace_id,
    )


def adapt_consume_to_scheduler_input(record: ExecutionConsumeRecord) -> SchedulerInputAdaptResult:
    try:
        if record.status != "accepted":
            return SchedulerInputAdaptResult(
                status="skipped",
                scheduler_input=None,
                errors=["consume_status_not_accepted"],
            )

        if record.scheduler_task_type not in SUPPORTED_TASK_TYPES:
            return SchedulerInputAdaptResult(
                status="skipped",
                scheduler_input=None,
                errors=["unsupported_task"],
            )

        errors = validate_consume_record(record)
        if errors:
            return SchedulerInputAdaptResult(status="failed", scheduler_input=None, errors=errors)

        scheduler_input = build_scheduler_input(record)
        return SchedulerInputAdaptResult(status="accepted", scheduler_input=scheduler_input, errors=[])
    except Exception as exc:  # pragma: no cover - defensive path
        return SchedulerInputAdaptResult(status="failed", scheduler_input=None, errors=[f"exception:{exc}"])


__all__ = [
    "SUPPORTED_TASK_TYPES",
    "SchedulerInputRecord",
    "SchedulerInputAdaptResult",
    "validate_consume_record",
    "build_scheduler_input",
    "adapt_consume_to_scheduler_input",
]
