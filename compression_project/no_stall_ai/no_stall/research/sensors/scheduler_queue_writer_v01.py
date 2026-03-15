from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Iterator, Union

from .scheduler_enqueue_record_schema_v01 import (
    SchedulerEnqueueRecord,
    make_uniqueness_key,
    validate_enqueue_record,
)


PathLike = Union[str, Path]


class SchedulerQueueWriteError(RuntimeError):
    pass


class SchedulerQueueReadError(RuntimeError):
    pass


@dataclass
class SchedulerQueueWriteResult:
    processed_count: int = 0
    written_count: int = 0
    skipped_duplicate_count: int = 0
    failed_validation_count: int = 0
    skip_reasons: dict[str, int] = field(default_factory=dict)
    fail_reasons: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        return {
            "processed_count": self.processed_count,
            "written_count": self.written_count,
            "skipped_duplicate_count": self.skipped_duplicate_count,
            "failed_validation_count": self.failed_validation_count,
            "skip_reasons": dict(self.skip_reasons),
            "fail_reasons": dict(self.fail_reasons),
        }


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def iter_scheduler_enqueue_records(log_path: PathLike) -> Iterator[SchedulerEnqueueRecord]:
    path = Path(log_path)
    if not path.exists():
        return

    try:
        with path.open("r", encoding="utf-8") as fh:
            for line_no, raw_line in enumerate(fh, start=1):
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    payload = json.loads(line)
                    yield SchedulerEnqueueRecord.from_dict(payload)
                except Exception as exc:
                    raise SchedulerQueueReadError(
                        f"failed to decode scheduler queue line: path={path}, line={line_no}"
                    ) from exc
    except SchedulerQueueReadError:
        raise
    except Exception as exc:  # pragma: no cover - defensive path
        raise SchedulerQueueReadError(f"failed to read scheduler queue log: path={path}") from exc


def load_scheduler_enqueue_records(log_path: PathLike) -> list[SchedulerEnqueueRecord]:
    return list(iter_scheduler_enqueue_records(log_path))


def append_scheduler_enqueue_record(
    log_path: PathLike,
    record: SchedulerEnqueueRecord,
) -> SchedulerQueueWriteResult:
    return append_scheduler_enqueue_records(log_path, [record])


def append_scheduler_enqueue_records(
    log_path: PathLike,
    records: Iterable[SchedulerEnqueueRecord],
) -> SchedulerQueueWriteResult:
    path = Path(log_path)
    _ensure_parent(path)

    existing_keys: set[str] = set()
    if path.exists():
        for existing in iter_scheduler_enqueue_records(path):
            existing_keys.add(make_uniqueness_key(existing))

    result = SchedulerQueueWriteResult()
    skip_reasons: Counter[str] = Counter()
    fail_reasons: Counter[str] = Counter()

    try:
        with path.open("a", encoding="utf-8", newline="\n") as fh:
            for index, record in enumerate(records, start=1):
                result.processed_count += 1
                errors = validate_enqueue_record(record)
                if errors:
                    result.failed_validation_count += 1
                    fail_reasons[errors[0]] += 1
                    continue

                uniqueness_key = make_uniqueness_key(record)
                if uniqueness_key in existing_keys:
                    result.skipped_duplicate_count += 1
                    skip_reasons["duplicate_at_write"] += 1
                    continue

                try:
                    line = json.dumps(record.to_dict(), ensure_ascii=False)
                    fh.write(line)
                    fh.write("\n")
                except Exception as exc:  # pragma: no cover - defensive path
                    raise SchedulerQueueWriteError(
                        f"failed to append scheduler queue record: path={path}, index={index}, "
                        f"request_id={record.request_id}"
                    ) from exc

                result.written_count += 1
                existing_keys.add(uniqueness_key)
    except SchedulerQueueWriteError:
        raise
    except Exception as exc:  # pragma: no cover - defensive path
        raise SchedulerQueueWriteError(f"failed to open/append scheduler queue log: path={path}") from exc

    result.skip_reasons = dict(skip_reasons)
    result.fail_reasons = dict(fail_reasons)
    return result


__all__ = [
    "SchedulerQueueWriteError",
    "SchedulerQueueReadError",
    "SchedulerQueueWriteResult",
    "append_scheduler_enqueue_record",
    "append_scheduler_enqueue_records",
    "iter_scheduler_enqueue_records",
    "load_scheduler_enqueue_records",
]
