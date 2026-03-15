from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from no_stall.research.sensors.scheduler_execution_manifest_writer_v01 import (
    ExecutionManifestWriteError,
    SchedulerExecutionManifest,
    append_execution_manifest,
    append_execution_manifests,
    iter_execution_manifests,
    load_execution_manifests,
)


def _manifest(
    *,
    runtime_mode: str = "normal",
    run_id: str = "run-001",
    demo_ok: bool = True,
) -> SchedulerExecutionManifest:
    started = datetime.now(timezone.utc)
    finished = started + timedelta(seconds=1)
    return SchedulerExecutionManifest(
        run_id=run_id,
        runtime_mode=runtime_mode,
        started_at=started,
        finished_at=finished,
        seeded_count=3,
        consumer_processed=3,
        consumer_evaluated=1,
        consumer_skipped=1,
        consumer_failed=1,
        executor_processed=3,
        executor_executed=1 if runtime_mode == "normal" else 0,
        executor_skipped=2 if runtime_mode == "normal" else 3,
        executor_failed=0,
        result_processed=3,
        result_written=3 if runtime_mode == "normal" else 0,
        result_skipped_non_persistent_mode=0 if runtime_mode == "normal" else 3,
        result_failed_validation=0,
        demo_ok=demo_ok,
    )


def test_append_and_load_valid_manifest(tmp_path: Path) -> None:
    log_path = tmp_path / "execution_manifest.ndjson"
    manifest = _manifest()
    written = append_execution_manifest(log_path, manifest)
    assert written == 1

    loaded = load_execution_manifests(log_path)
    assert len(loaded) == 1
    assert loaded[0].run_id == "run-001"
    assert loaded[0].runtime_mode == "normal"
    assert loaded[0].demo_ok is True


def test_append_multiple_and_iter_schema_compatible(tmp_path: Path) -> None:
    log_path = tmp_path / "execution_manifest.ndjson"
    manifests = [_manifest(run_id="run-001"), _manifest(runtime_mode="dry-run", run_id="run-002")]
    written = append_execution_manifests(log_path, manifests)
    assert written == 2

    iterated = list(iter_execution_manifests(log_path))
    loaded = load_execution_manifests(log_path)
    assert len(iterated) == 2
    assert len(loaded) == 2
    assert [m.run_id for m in loaded] == ["run-001", "run-002"]
    assert [m.runtime_mode for m in loaded] == ["normal", "dry-run"]


def test_invalid_runtime_mode_manifest_fails(tmp_path: Path) -> None:
    log_path = tmp_path / "execution_manifest.ndjson"
    invalid = _manifest(runtime_mode="invalid-mode")
    with pytest.raises(ExecutionManifestWriteError):
        append_execution_manifest(log_path, invalid)


def test_invalid_time_range_manifest_fails(tmp_path: Path) -> None:
    log_path = tmp_path / "execution_manifest.ndjson"
    invalid = _manifest()
    invalid.started_at, invalid.finished_at = invalid.finished_at, invalid.started_at
    with pytest.raises(ExecutionManifestWriteError):
        append_execution_manifest(log_path, invalid)
