from __future__ import annotations

from pathlib import Path

from no_stall.research.sensors.scheduler_execution_result_writer_v01 import (
    append_execution_result,
    append_execution_results,
    iter_execution_results,
    load_execution_results,
)
from no_stall.research.sensors.scheduler_queue_executor_v01 import SchedulerQueueExecutionResult


def _result(
    *,
    status: str = "executed",
    runtime_mode: str = "normal",
    candidate_id: str = "cand-001",
    request_id: str = "req-001",
) -> SchedulerQueueExecutionResult:
    return SchedulerQueueExecutionResult(
        status=status,
        reason="executed" if status == "executed" else "reason",
        runtime_mode=runtime_mode,
        executor_id="scheduler_queue_executor_v01",
        candidate_id=candidate_id,
        request_id=request_id,
        trace_id="trace-001",
        scheduler_task_type="research.analyze_regression",
        result_locator={"experiment_id": "exp-001"},
    )


def test_append_valid_execution_result(tmp_path: Path) -> None:
    log_path = tmp_path / "execution_results.ndjson"
    result = _result()

    summary = append_execution_result(log_path, result)

    assert summary.processed_count == 1
    assert summary.written_count == 1
    assert summary.skipped_non_persistent_mode_count == 0
    assert summary.failed_validation_count == 0

    loaded = load_execution_results(log_path)
    assert len(loaded) == 1
    assert loaded[0].candidate_id == "cand-001"
    assert loaded[0].status == "executed"


def test_dry_run_and_replay_are_skipped_non_persistent(tmp_path: Path) -> None:
    log_path = tmp_path / "execution_results.ndjson"
    results = [
        _result(runtime_mode="dry-run", candidate_id="cand-dry"),
        _result(runtime_mode="replay", candidate_id="cand-replay"),
    ]

    summary = append_execution_results(log_path, results)

    assert summary.processed_count == 2
    assert summary.written_count == 0
    assert summary.skipped_non_persistent_mode_count == 2
    assert summary.skip_reasons.get("non_persistent_mode") == 2
    assert load_execution_results(log_path) == []


def test_invalid_execution_result_fails_validation(tmp_path: Path) -> None:
    log_path = tmp_path / "execution_results.ndjson"
    invalid = _result(runtime_mode="invalid-mode", candidate_id="cand-invalid")

    summary = append_execution_result(log_path, invalid)

    assert summary.processed_count == 1
    assert summary.written_count == 0
    assert summary.failed_validation_count == 1
    assert summary.fail_reasons.get("invalid_runtime_mode") == 1
    assert load_execution_results(log_path) == []


def test_iter_and_load_execution_results_are_schema_compatible(tmp_path: Path) -> None:
    log_path = tmp_path / "execution_results.ndjson"
    results = [
        _result(candidate_id="cand-001", request_id="req-001"),
        _result(candidate_id="cand-002", request_id="req-002"),
    ]
    summary = append_execution_results(log_path, results)
    assert summary.written_count == 2

    iterated = list(iter_execution_results(log_path))
    loaded = load_execution_results(log_path)
    assert len(iterated) == 2
    assert len(loaded) == 2
    assert [x.candidate_id for x in loaded] == ["cand-001", "cand-002"]
    assert [x.runtime_mode for x in loaded] == ["normal", "normal"]
