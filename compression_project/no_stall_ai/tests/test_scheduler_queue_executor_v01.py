from __future__ import annotations

from no_stall.research.sensors.scheduler_queue_executor_adapter_v01 import (
    SchedulerQueueExecutorCandidate,
)
from no_stall.research.sensors.scheduler_queue_executor_v01 import (
    EXECUTED_STATUS,
    FAILED_EXECUTION_STATUS,
    SKIPPED_EXECUTION_STATUS,
    execute_scheduler_queue_candidate,
    execute_scheduler_queue_candidates,
    validate_execution_result,
)


def _candidate(
    *,
    task_type: str = "research.analyze_regression",
    target_locator: dict[str, str] | None = None,
    runtime_mode: str = "normal",
) -> SchedulerQueueExecutorCandidate:
    return SchedulerQueueExecutorCandidate(
        request_id="req-executor-001",
        trace_id="trace-executor-001",
        scheduler_task_type=task_type,
        status_from_consumer="evaluated",
        reason="accepted",
        target_locator=target_locator if target_locator is not None else {"experiment_id": "exp-executor-001"},
        runtime_mode=runtime_mode,
        payload_version="0.1.0",
    )


def test_valid_candidate_is_executed_in_normal_mode() -> None:
    candidate = _candidate()
    result = execute_scheduler_queue_candidate(candidate, runtime_mode="normal")

    assert result.status == EXECUTED_STATUS
    assert result.reason == "executed"
    assert result.runtime_mode == "normal"
    assert result.executor_id == "scheduler_queue_executor_v01"
    assert result.result_locator is not None
    assert result.result_locator.get("experiment_id") == "exp-executor-001"
    assert validate_execution_result(result) == []


def test_missing_locator_fails_execution_contract() -> None:
    candidate = _candidate(target_locator={})
    result = execute_scheduler_queue_candidate(candidate, runtime_mode="normal")

    assert result.status == FAILED_EXECUTION_STATUS
    assert result.reason == "missing_target_locator"
    assert result.result_locator is None
    assert validate_execution_result(result) == []


def test_dry_run_mode_skips_execution_without_side_effect() -> None:
    candidate = _candidate(runtime_mode="dry-run")
    result = execute_scheduler_queue_candidate(candidate, runtime_mode="dry-run")

    assert result.status == SKIPPED_EXECUTION_STATUS
    assert result.reason == "non_persistent_mode"
    assert result.runtime_mode == "dry-run"
    assert result.result_locator is None
    assert validate_execution_result(result) == []


def test_invalid_runtime_mode_fails_execution_contract() -> None:
    candidate = _candidate()
    result = execute_scheduler_queue_candidate(candidate, runtime_mode="invalid-mode")

    assert result.status == FAILED_EXECUTION_STATUS
    assert result.reason == "invalid_runtime_mode"
    assert result.runtime_mode == "invalid-mode"
    assert result.result_locator is None
    assert validate_execution_result(result) == ["invalid_runtime_mode"]


def test_execute_scheduler_queue_candidates_aggregates_counts() -> None:
    candidates = [
        _candidate(task_type="research.analyze_regression"),
        _candidate(task_type="research.ceiling_probe"),
        _candidate(target_locator={}),
    ]
    batch = execute_scheduler_queue_candidates(candidates, runtime_mode="normal")

    assert batch.runtime_mode == "normal"
    assert batch.processed_count == 3
    assert batch.executed_count == 2
    assert batch.skipped_count == 0
    assert batch.failed_count == 1
    assert len(batch.results) == 3
