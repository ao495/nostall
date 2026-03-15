from __future__ import annotations

import json
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Iterator, Union

from .scheduler_enqueue_record_schema_v01 import (
    ALLOWED_RUNTIME_MODES,
    SchedulerEnqueueRecord,
)
from .scheduler_queue_writer_v01 import load_scheduler_enqueue_records


PathLike = Union[str, Path]

SUPPORTED_TASK_TYPES = {
    "research.analyze_regression",
    "research.ceiling_probe",
}

TERMINAL_STATUSES = {
    "evaluated",
    "skipped",
    "failed",
}


class SchedulerQueueConsumeError(RuntimeError):
    pass


@dataclass
class SchedulerQueueConsumeResult:
    runtime_mode: str
    total_records: int = 0
    processed_count: int = 0
    evaluated_count: int = 0
    skipped_count: int = 0
    failed_count: int = 0
    unchanged_count: int = 0

    def to_dict(self) -> dict[str, object]:
        return {
            "runtime_mode": self.runtime_mode,
            "total_records": self.total_records,
            "processed_count": self.processed_count,
            "evaluated_count": self.evaluated_count,
            "skipped_count": self.skipped_count,
            "failed_count": self.failed_count,
            "unchanged_count": self.unchanged_count,
        }


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _is_non_empty_string(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _has_locator(record: SchedulerEnqueueRecord) -> bool:
    locator = record.target_locator if isinstance(record.target_locator, dict) else {}
    return _is_non_empty_string(locator.get("experiment_id")) or _is_non_empty_string(
        locator.get("result_path")
    )


def _validate_runtime_mode(runtime_mode: str) -> None:
    if runtime_mode not in ALLOWED_RUNTIME_MODES:
        raise SchedulerQueueConsumeError(f"invalid_runtime_mode:{runtime_mode}")


def iter_queued_scheduler_records(
    records: Iterable[SchedulerEnqueueRecord],
) -> Iterator[SchedulerEnqueueRecord]:
    for record in records:
        if record.status == "queued":
            yield record


def decide_queue_transition(record: SchedulerEnqueueRecord) -> tuple[str, str]:
    if record.status != "queued":
        return record.status, "terminal_status"
    if not _is_non_empty_string(record.request_id):
        return "failed", "missing_request_id"
    if not _is_non_empty_string(record.trace_id):
        return "failed", "missing_trace_id"
    if not _has_locator(record):
        return "failed", "missing_target_locator"
    if record.scheduler_task_type not in SUPPORTED_TASK_TYPES:
        return "skipped", "unsupported_task"
    return "evaluated", "accepted"


def apply_queue_status_transition(
    record: SchedulerEnqueueRecord,
    status_to: str,
    reason: str,
    consumer_id: str,
) -> SchedulerEnqueueRecord:
    if record.status in TERMINAL_STATUSES and status_to != record.status:
        raise SchedulerQueueConsumeError(
            f"terminal_status_transition_forbidden: status={record.status} -> {status_to}"
        )
    return replace(
        record,
        status=status_to,
        reason=reason,
        updated_at=_utc_now(),
        consumer_id=consumer_id,
    )


def consume_scheduler_queue_record(
    record: SchedulerEnqueueRecord,
    *,
    consumer_id: str = "scheduler_queue_consumer_v01",
    runtime_mode: str = "normal",
) -> tuple[SchedulerEnqueueRecord, bool]:
    _validate_runtime_mode(runtime_mode)

    if record.status != "queued":
        return record, False

    status_to, reason = decide_queue_transition(record)
    transitioned = apply_queue_status_transition(
        record,
        status_to=status_to,
        reason=reason,
        consumer_id=consumer_id,
    )
    return transitioned, True


def _write_records(path: Path, records: list[SchedulerEnqueueRecord]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    try:
        with temp_path.open("w", encoding="utf-8", newline="\n") as fh:
            for record in records:
                fh.write(json.dumps(record.to_dict(), ensure_ascii=False))
                fh.write("\n")
        temp_path.replace(path)
    except Exception as exc:  # pragma: no cover - defensive path
        raise SchedulerQueueConsumeError(f"failed to persist queue consume result: path={path}") from exc
    finally:
        if temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass


def consume_scheduler_queue(
    log_path: PathLike,
    *,
    consumer_id: str = "scheduler_queue_consumer_v01",
    runtime_mode: str = "normal",
) -> SchedulerQueueConsumeResult:
    _validate_runtime_mode(runtime_mode)

    path = Path(log_path)
    records = load_scheduler_enqueue_records(path)
    updated_records: list[SchedulerEnqueueRecord] = []

    result = SchedulerQueueConsumeResult(runtime_mode=runtime_mode, total_records=len(records))

    for record in records:
        if record.status != "queued":
            result.unchanged_count += 1
            updated_records.append(record)
            continue

        transitioned, changed = consume_scheduler_queue_record(
            record,
            consumer_id=consumer_id,
            runtime_mode=runtime_mode,
        )
        updated_records.append(transitioned)
        if changed:
            result.processed_count += 1
            if transitioned.status == "evaluated":
                result.evaluated_count += 1
            elif transitioned.status == "skipped":
                result.skipped_count += 1
            elif transitioned.status == "failed":
                result.failed_count += 1
        else:
            result.unchanged_count += 1

    if runtime_mode == "normal":
        _write_records(path, updated_records)

    return result


__all__ = [
    "SUPPORTED_TASK_TYPES",
    "TERMINAL_STATUSES",
    "SchedulerQueueConsumeError",
    "SchedulerQueueConsumeResult",
    "iter_queued_scheduler_records",
    "decide_queue_transition",
    "apply_queue_status_transition",
    "consume_scheduler_queue_record",
    "consume_scheduler_queue",
]
