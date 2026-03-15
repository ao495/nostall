from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Iterator, Union
from uuid import uuid4

from .scheduler_enqueue_record_schema_v01 import ALLOWED_RUNTIME_MODES


PathLike = Union[str, Path]
manifest_version = "0.1.0"


class ExecutionManifestWriteError(RuntimeError):
    pass


class ExecutionManifestReadError(RuntimeError):
    pass


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


@dataclass
class SchedulerExecutionManifest:
    runtime_mode: str
    started_at: datetime
    finished_at: datetime
    seeded_count: int
    consumer_processed: int
    consumer_evaluated: int
    consumer_skipped: int
    consumer_failed: int
    executor_processed: int
    executor_executed: int
    executor_skipped: int
    executor_failed: int
    result_processed: int
    result_written: int
    result_skipped_non_persistent_mode: int
    result_failed_validation: int
    demo_ok: bool
    run_id: str = field(default_factory=lambda: str(uuid4()))
    pipeline_version: str = "scheduler_execution_pipeline_v01"
    manifest_version: str = manifest_version

    def to_dict(self) -> dict[str, object]:
        return {
            "run_id": self.run_id,
            "pipeline_version": self.pipeline_version,
            "manifest_version": self.manifest_version,
            "runtime_mode": self.runtime_mode,
            "started_at": self.started_at.isoformat(),
            "finished_at": self.finished_at.isoformat(),
            "seeded_count": self.seeded_count,
            "consumer_processed": self.consumer_processed,
            "consumer_evaluated": self.consumer_evaluated,
            "consumer_skipped": self.consumer_skipped,
            "consumer_failed": self.consumer_failed,
            "executor_processed": self.executor_processed,
            "executor_executed": self.executor_executed,
            "executor_skipped": self.executor_skipped,
            "executor_failed": self.executor_failed,
            "result_processed": self.result_processed,
            "result_written": self.result_written,
            "result_skipped_non_persistent_mode": self.result_skipped_non_persistent_mode,
            "result_failed_validation": self.result_failed_validation,
            "demo_ok": bool(self.demo_ok),
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "SchedulerExecutionManifest":
        return cls(
            run_id=str(data.get("run_id", uuid4())),
            pipeline_version=str(data.get("pipeline_version", "scheduler_execution_pipeline_v01")),
            manifest_version=str(data.get("manifest_version", manifest_version)),
            runtime_mode=str(data.get("runtime_mode", "")),
            started_at=_parse_timestamp(str(data.get("started_at", _utc_now().isoformat()))),
            finished_at=_parse_timestamp(str(data.get("finished_at", _utc_now().isoformat()))),
            seeded_count=int(data.get("seeded_count", 0)),
            consumer_processed=int(data.get("consumer_processed", 0)),
            consumer_evaluated=int(data.get("consumer_evaluated", 0)),
            consumer_skipped=int(data.get("consumer_skipped", 0)),
            consumer_failed=int(data.get("consumer_failed", 0)),
            executor_processed=int(data.get("executor_processed", 0)),
            executor_executed=int(data.get("executor_executed", 0)),
            executor_skipped=int(data.get("executor_skipped", 0)),
            executor_failed=int(data.get("executor_failed", 0)),
            result_processed=int(data.get("result_processed", 0)),
            result_written=int(data.get("result_written", 0)),
            result_skipped_non_persistent_mode=int(data.get("result_skipped_non_persistent_mode", 0)),
            result_failed_validation=int(data.get("result_failed_validation", 0)),
            demo_ok=bool(data.get("demo_ok", False)),
        )


def validate_execution_manifest(manifest: SchedulerExecutionManifest) -> list[str]:
    errors: list[str] = []
    if not manifest.run_id.strip():
        errors.append("missing_run_id")
    if manifest.runtime_mode not in ALLOWED_RUNTIME_MODES:
        errors.append("invalid_runtime_mode")
    if manifest.finished_at < manifest.started_at:
        errors.append("invalid_time_range")
    if (
        manifest.consumer_evaluated + manifest.consumer_skipped + manifest.consumer_failed
        != manifest.consumer_processed
    ):
        errors.append("inconsistent_consumer_counts")
    if (
        manifest.executor_executed + manifest.executor_skipped + manifest.executor_failed
        != manifest.executor_processed
    ):
        errors.append("inconsistent_executor_counts")
    if manifest.result_processed != manifest.executor_processed:
        errors.append("inconsistent_result_processed")
    if manifest.result_written > manifest.result_processed:
        errors.append("invalid_result_written")
    return errors


def iter_execution_manifests(log_path: PathLike) -> Iterator[SchedulerExecutionManifest]:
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
                    yield SchedulerExecutionManifest.from_dict(payload)
                except Exception as exc:
                    raise ExecutionManifestReadError(
                        f"failed to decode execution manifest line: path={path}, line={line_no}"
                    ) from exc
    except ExecutionManifestReadError:
        raise
    except Exception as exc:  # pragma: no cover - defensive path
        raise ExecutionManifestReadError(f"failed to read execution manifest log: path={path}") from exc


def load_execution_manifests(log_path: PathLike) -> list[SchedulerExecutionManifest]:
    return list(iter_execution_manifests(log_path))


def append_execution_manifest(log_path: PathLike, manifest: SchedulerExecutionManifest) -> int:
    return append_execution_manifests(log_path, [manifest])


def append_execution_manifests(log_path: PathLike, manifests: Iterable[SchedulerExecutionManifest]) -> int:
    path = Path(log_path)
    _ensure_parent(path)
    written = 0

    try:
        with path.open("a", encoding="utf-8", newline="\n") as fh:
            for index, manifest in enumerate(manifests, start=1):
                errors = validate_execution_manifest(manifest)
                if errors:
                    raise ExecutionManifestWriteError(
                        f"invalid execution manifest: path={path}, index={index}, "
                        f"run_id={manifest.run_id}, reason={errors[0]}"
                    )
                try:
                    fh.write(json.dumps(manifest.to_dict(), ensure_ascii=False))
                    fh.write("\n")
                except Exception as exc:  # pragma: no cover - defensive path
                    raise ExecutionManifestWriteError(
                        f"failed to append execution manifest: path={path}, index={index}, "
                        f"run_id={manifest.run_id}"
                    ) from exc
                written += 1
    except ExecutionManifestWriteError:
        raise
    except Exception as exc:  # pragma: no cover - defensive path
        raise ExecutionManifestWriteError(f"failed to open/append execution manifest log: path={path}") from exc

    return written


__all__ = [
    "manifest_version",
    "ExecutionManifestWriteError",
    "ExecutionManifestReadError",
    "SchedulerExecutionManifest",
    "validate_execution_manifest",
    "append_execution_manifest",
    "append_execution_manifests",
    "iter_execution_manifests",
    "load_execution_manifests",
]
