from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .scheduler_enqueue_record_schema_v01 import ALLOWED_RUNTIME_MODES, SchedulerEnqueueRecord


SUPPORTED_TASK_TYPES = {
    "research.analyze_regression",
    "research.ceiling_probe",
}

ACCEPTED_EXECUTOR_DECISION = "accepted_for_execution"
SKIPPED_EXECUTOR_DECISION = "skipped_execution"
FAILED_EXECUTOR_DECISION = "failed_execution_contract"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _is_non_empty_string(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _extract_target_locator(record: SchedulerEnqueueRecord) -> dict[str, str]:
    locator = record.target_locator if isinstance(record.target_locator, dict) else {}
    result: dict[str, str] = {}
    experiment_id = locator.get("experiment_id")
    result_path = locator.get("result_path")
    if _is_non_empty_string(experiment_id):
        result["experiment_id"] = str(experiment_id).strip()
    if _is_non_empty_string(result_path):
        result["result_path"] = str(result_path).strip()
    return result


@dataclass
class SchedulerQueueExecutorCandidate:
    request_id: str
    trace_id: str
    scheduler_task_type: str
    status_from_consumer: str
    reason: str
    target_locator: dict[str, str]
    runtime_mode: str
    payload_version: str
    executor_input_id: str = field(default_factory=lambda: str(uuid4()))
    consumer_id: str | None = None
    updated_at: datetime | None = None
    payload: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "executor_input_id": self.executor_input_id,
            "request_id": self.request_id,
            "trace_id": self.trace_id,
            "scheduler_task_type": self.scheduler_task_type,
            "status_from_consumer": self.status_from_consumer,
            "reason": self.reason,
            "target_locator": dict(self.target_locator),
            "consumer_id": self.consumer_id,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "runtime_mode": self.runtime_mode,
            "payload_version": self.payload_version,
            "payload": dict(self.payload),
        }


@dataclass
class SchedulerQueueExecutorDecision:
    decision_status: str
    reason: str
    runtime_mode: str
    queue_status: str
    candidate: SchedulerQueueExecutorCandidate | None = None
    decided_at: datetime = field(default_factory=_utc_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "decision_status": self.decision_status,
            "reason": self.reason,
            "runtime_mode": self.runtime_mode,
            "queue_status": self.queue_status,
            "decided_at": self.decided_at.isoformat(),
            "candidate": self.candidate.to_dict() if self.candidate is not None else None,
        }


def validate_executor_candidate(candidate: SchedulerQueueExecutorCandidate) -> list[str]:
    errors: list[str] = []
    if not _is_non_empty_string(candidate.request_id):
        errors.append("missing_request_id")
    if not _is_non_empty_string(candidate.trace_id):
        errors.append("missing_trace_id")
    if not _is_non_empty_string(candidate.scheduler_task_type):
        errors.append("missing_scheduler_task_type")
    elif candidate.scheduler_task_type not in SUPPORTED_TASK_TYPES:
        errors.append("unsupported_task")
    if not _is_non_empty_string(candidate.payload_version):
        errors.append("missing_payload_version")
    if candidate.runtime_mode not in ALLOWED_RUNTIME_MODES:
        errors.append("invalid_runtime_mode")
    if not candidate.target_locator:
        errors.append("missing_target_locator")
    return errors


def should_accept_for_execution(
    record: SchedulerEnqueueRecord,
    *,
    runtime_mode: str = "normal",
) -> tuple[bool, str, str]:
    if runtime_mode not in ALLOWED_RUNTIME_MODES:
        return False, FAILED_EXECUTOR_DECISION, "invalid_runtime_mode"

    if record.status == "skipped":
        return False, SKIPPED_EXECUTOR_DECISION, "queue_status_skipped"
    if record.status == "failed":
        return False, SKIPPED_EXECUTOR_DECISION, "queue_status_failed"
    if record.status != "evaluated":
        return False, FAILED_EXECUTOR_DECISION, "unsupported_queue_status"

    if record.scheduler_task_type not in SUPPORTED_TASK_TYPES:
        return False, SKIPPED_EXECUTOR_DECISION, "unsupported_task"
    if not _is_non_empty_string(record.request_id):
        return False, FAILED_EXECUTOR_DECISION, "missing_request_id"
    if not _is_non_empty_string(record.trace_id):
        return False, FAILED_EXECUTOR_DECISION, "missing_trace_id"

    locator = _extract_target_locator(record)
    if not locator:
        return False, FAILED_EXECUTOR_DECISION, "missing_target_locator"

    return True, ACCEPTED_EXECUTOR_DECISION, "accepted"


def adapt_queue_record_to_executor_candidate(
    record: SchedulerEnqueueRecord,
    *,
    runtime_mode: str = "normal",
) -> SchedulerQueueExecutorDecision:
    accepted, decision_status, reason = should_accept_for_execution(record, runtime_mode=runtime_mode)
    if not accepted:
        return SchedulerQueueExecutorDecision(
            decision_status=decision_status,
            reason=reason,
            runtime_mode=runtime_mode,
            queue_status=record.status,
            candidate=None,
        )

    candidate = SchedulerQueueExecutorCandidate(
        request_id=record.request_id,
        trace_id=record.trace_id,
        scheduler_task_type=record.scheduler_task_type,
        status_from_consumer=record.status,
        reason=record.reason,
        target_locator=_extract_target_locator(record),
        consumer_id=record.consumer_id,
        updated_at=record.updated_at,
        runtime_mode=runtime_mode,
        payload_version=record.payload_version,
        payload=dict(record.payload or {}),
    )
    candidate_errors = validate_executor_candidate(candidate)
    if candidate_errors:
        return SchedulerQueueExecutorDecision(
            decision_status=FAILED_EXECUTOR_DECISION,
            reason=candidate_errors[0],
            runtime_mode=runtime_mode,
            queue_status=record.status,
            candidate=None,
        )

    return SchedulerQueueExecutorDecision(
        decision_status=ACCEPTED_EXECUTOR_DECISION,
        reason="accepted",
        runtime_mode=runtime_mode,
        queue_status=record.status,
        candidate=candidate,
    )


__all__ = [
    "SUPPORTED_TASK_TYPES",
    "ACCEPTED_EXECUTOR_DECISION",
    "SKIPPED_EXECUTOR_DECISION",
    "FAILED_EXECUTOR_DECISION",
    "SchedulerQueueExecutorCandidate",
    "SchedulerQueueExecutorDecision",
    "validate_executor_candidate",
    "should_accept_for_execution",
    "adapt_queue_record_to_executor_candidate",
]
