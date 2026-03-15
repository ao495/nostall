from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable

from .scheduler_enqueue_record_schema_v01 import ALLOWED_RUNTIME_MODES
from .scheduler_queue_executor_adapter_v01 import (
    SUPPORTED_TASK_TYPES,
    SchedulerQueueExecutorCandidate,
    validate_executor_candidate,
)


EXECUTED_STATUS = "executed"
SKIPPED_EXECUTION_STATUS = "skipped_execution"
FAILED_EXECUTION_STATUS = "failed_execution"

ALLOWED_EXECUTION_STATUSES = {
    EXECUTED_STATUS,
    SKIPPED_EXECUTION_STATUS,
    FAILED_EXECUTION_STATUS,
}

NON_PERSISTENT_MODES = {"dry-run", "replay"}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


def _is_non_empty_string(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _extract_result_locator(candidate: SchedulerQueueExecutorCandidate) -> dict[str, str] | None:
    locator = dict(candidate.target_locator or {})
    if not locator:
        return None
    result_locator = dict(locator)
    result_locator["executor_input_id"] = candidate.executor_input_id
    return result_locator


@dataclass
class SchedulerQueueExecutionResult:
    status: str
    reason: str
    runtime_mode: str
    executor_id: str
    candidate_id: str
    request_id: str
    trace_id: str
    scheduler_task_type: str
    executed_at: datetime = field(default_factory=_utc_now)
    result_locator: dict[str, str] | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "reason": self.reason,
            "runtime_mode": self.runtime_mode,
            "executor_id": self.executor_id,
            "candidate_id": self.candidate_id,
            "request_id": self.request_id,
            "trace_id": self.trace_id,
            "scheduler_task_type": self.scheduler_task_type,
            "executed_at": self.executed_at.isoformat(),
            "result_locator": dict(self.result_locator) if self.result_locator is not None else None,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "SchedulerQueueExecutionResult":
        result_locator = data.get("result_locator")
        return cls(
            status=str(data.get("status", "")),
            reason=str(data.get("reason", "")),
            runtime_mode=str(data.get("runtime_mode", "normal")),
            executor_id=str(data.get("executor_id", "")),
            candidate_id=str(data.get("candidate_id", "")),
            request_id=str(data.get("request_id", "")),
            trace_id=str(data.get("trace_id", "")),
            scheduler_task_type=str(data.get("scheduler_task_type", "")),
            executed_at=_parse_timestamp(str(data.get("executed_at", _utc_now().isoformat()))),
            result_locator=dict(result_locator) if isinstance(result_locator, dict) else None,
        )


@dataclass
class SchedulerQueueExecutionBatchResult:
    runtime_mode: str
    processed_count: int = 0
    executed_count: int = 0
    skipped_count: int = 0
    failed_count: int = 0
    results: list[SchedulerQueueExecutionResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "runtime_mode": self.runtime_mode,
            "processed_count": self.processed_count,
            "executed_count": self.executed_count,
            "skipped_count": self.skipped_count,
            "failed_count": self.failed_count,
            "results": [result.to_dict() for result in self.results],
        }


def validate_execution_result(result: SchedulerQueueExecutionResult) -> list[str]:
    errors: list[str] = []
    if result.status not in ALLOWED_EXECUTION_STATUSES:
        errors.append("invalid_execution_status")
    if result.runtime_mode not in ALLOWED_RUNTIME_MODES:
        errors.append("invalid_runtime_mode")
    if not _is_non_empty_string(result.executor_id):
        errors.append("missing_executor_id")
    if not _is_non_empty_string(result.request_id):
        errors.append("missing_request_id")
    if not _is_non_empty_string(result.trace_id):
        errors.append("missing_trace_id")
    if not _is_non_empty_string(result.scheduler_task_type):
        errors.append("missing_scheduler_task_type")
    return errors


def execute_scheduler_queue_candidate(
    candidate: SchedulerQueueExecutorCandidate,
    *,
    runtime_mode: str = "normal",
    executor_id: str = "scheduler_queue_executor_v01",
) -> SchedulerQueueExecutionResult:
    if runtime_mode not in ALLOWED_RUNTIME_MODES:
        return SchedulerQueueExecutionResult(
            status=FAILED_EXECUTION_STATUS,
            reason="invalid_runtime_mode",
            runtime_mode=runtime_mode,
            executor_id=executor_id,
            candidate_id=candidate.executor_input_id,
            request_id=candidate.request_id,
            trace_id=candidate.trace_id,
            scheduler_task_type=candidate.scheduler_task_type,
            result_locator=None,
        )

    candidate_errors = validate_executor_candidate(candidate)
    if candidate_errors:
        return SchedulerQueueExecutionResult(
            status=FAILED_EXECUTION_STATUS,
            reason=candidate_errors[0],
            runtime_mode=runtime_mode,
            executor_id=executor_id,
            candidate_id=candidate.executor_input_id,
            request_id=candidate.request_id,
            trace_id=candidate.trace_id,
            scheduler_task_type=candidate.scheduler_task_type,
            result_locator=None,
        )

    if candidate.scheduler_task_type not in SUPPORTED_TASK_TYPES:
        return SchedulerQueueExecutionResult(
            status=SKIPPED_EXECUTION_STATUS,
            reason="unsupported_task",
            runtime_mode=runtime_mode,
            executor_id=executor_id,
            candidate_id=candidate.executor_input_id,
            request_id=candidate.request_id,
            trace_id=candidate.trace_id,
            scheduler_task_type=candidate.scheduler_task_type,
            result_locator=None,
        )

    if runtime_mode in NON_PERSISTENT_MODES:
        return SchedulerQueueExecutionResult(
            status=SKIPPED_EXECUTION_STATUS,
            reason="non_persistent_mode",
            runtime_mode=runtime_mode,
            executor_id=executor_id,
            candidate_id=candidate.executor_input_id,
            request_id=candidate.request_id,
            trace_id=candidate.trace_id,
            scheduler_task_type=candidate.scheduler_task_type,
            result_locator=None,
        )

    return SchedulerQueueExecutionResult(
        status=EXECUTED_STATUS,
        reason="executed",
        runtime_mode=runtime_mode,
        executor_id=executor_id,
        candidate_id=candidate.executor_input_id,
        request_id=candidate.request_id,
        trace_id=candidate.trace_id,
        scheduler_task_type=candidate.scheduler_task_type,
        result_locator=_extract_result_locator(candidate),
    )


def execute_scheduler_queue_candidates(
    candidates: Iterable[SchedulerQueueExecutorCandidate],
    *,
    runtime_mode: str = "normal",
    executor_id: str = "scheduler_queue_executor_v01",
) -> SchedulerQueueExecutionBatchResult:
    batch = SchedulerQueueExecutionBatchResult(runtime_mode=runtime_mode)
    for candidate in candidates:
        result = execute_scheduler_queue_candidate(
            candidate,
            runtime_mode=runtime_mode,
            executor_id=executor_id,
        )
        batch.results.append(result)
        batch.processed_count += 1
        if result.status == EXECUTED_STATUS:
            batch.executed_count += 1
        elif result.status == SKIPPED_EXECUTION_STATUS:
            batch.skipped_count += 1
        elif result.status == FAILED_EXECUTION_STATUS:
            batch.failed_count += 1
    return batch


__all__ = [
    "EXECUTED_STATUS",
    "SKIPPED_EXECUTION_STATUS",
    "FAILED_EXECUTION_STATUS",
    "ALLOWED_EXECUTION_STATUSES",
    "SchedulerQueueExecutionResult",
    "SchedulerQueueExecutionBatchResult",
    "validate_execution_result",
    "execute_scheduler_queue_candidate",
    "execute_scheduler_queue_candidates",
]
