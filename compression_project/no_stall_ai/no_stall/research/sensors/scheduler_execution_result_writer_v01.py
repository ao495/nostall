from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Iterator, Union

from .scheduler_queue_executor_v01 import (
    NON_PERSISTENT_MODES,
    SchedulerQueueExecutionResult,
    validate_execution_result,
)


PathLike = Union[str, Path]


class ExecutionResultWriteError(RuntimeError):
    pass


class ExecutionResultReadError(RuntimeError):
    pass


@dataclass
class ExecutionResultWriteSummary:
    processed_count: int = 0
    written_count: int = 0
    skipped_non_persistent_mode_count: int = 0
    failed_validation_count: int = 0
    skip_reasons: dict[str, int] = field(default_factory=dict)
    fail_reasons: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        return {
            "processed_count": self.processed_count,
            "written_count": self.written_count,
            "skipped_non_persistent_mode_count": self.skipped_non_persistent_mode_count,
            "failed_validation_count": self.failed_validation_count,
            "skip_reasons": dict(self.skip_reasons),
            "fail_reasons": dict(self.fail_reasons),
        }


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def iter_execution_results(log_path: PathLike) -> Iterator[SchedulerQueueExecutionResult]:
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
                    yield SchedulerQueueExecutionResult.from_dict(payload)
                except Exception as exc:
                    raise ExecutionResultReadError(
                        f"failed to decode execution result line: path={path}, line={line_no}"
                    ) from exc
    except ExecutionResultReadError:
        raise
    except Exception as exc:  # pragma: no cover - defensive path
        raise ExecutionResultReadError(f"failed to read execution result log: path={path}") from exc


def load_execution_results(log_path: PathLike) -> list[SchedulerQueueExecutionResult]:
    return list(iter_execution_results(log_path))


def append_execution_result(
    log_path: PathLike,
    result: SchedulerQueueExecutionResult,
) -> ExecutionResultWriteSummary:
    return append_execution_results(log_path, [result])


def append_execution_results(
    log_path: PathLike,
    results: Iterable[SchedulerQueueExecutionResult],
) -> ExecutionResultWriteSummary:
    path = Path(log_path)
    _ensure_parent(path)

    summary = ExecutionResultWriteSummary()
    skip_reasons: Counter[str] = Counter()
    fail_reasons: Counter[str] = Counter()

    try:
        with path.open("a", encoding="utf-8", newline="\n") as fh:
            for index, result in enumerate(results, start=1):
                summary.processed_count += 1

                errors = validate_execution_result(result)
                if errors:
                    summary.failed_validation_count += 1
                    fail_reasons[errors[0]] += 1
                    continue

                if result.runtime_mode in NON_PERSISTENT_MODES:
                    summary.skipped_non_persistent_mode_count += 1
                    skip_reasons["non_persistent_mode"] += 1
                    continue

                try:
                    fh.write(json.dumps(result.to_dict(), ensure_ascii=False))
                    fh.write("\n")
                except Exception as exc:  # pragma: no cover - defensive path
                    raise ExecutionResultWriteError(
                        f"failed to append execution result: path={path}, index={index}, "
                        f"candidate_id={result.candidate_id}"
                    ) from exc

                summary.written_count += 1
    except ExecutionResultWriteError:
        raise
    except Exception as exc:  # pragma: no cover - defensive path
        raise ExecutionResultWriteError(f"failed to open/append execution result log: path={path}") from exc

    summary.skip_reasons = dict(skip_reasons)
    summary.fail_reasons = dict(fail_reasons)
    return summary


__all__ = [
    "ExecutionResultWriteError",
    "ExecutionResultReadError",
    "ExecutionResultWriteSummary",
    "append_execution_result",
    "append_execution_results",
    "iter_execution_results",
    "load_execution_results",
]
