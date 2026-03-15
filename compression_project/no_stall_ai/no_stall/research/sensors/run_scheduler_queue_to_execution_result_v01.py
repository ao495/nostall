from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from datetime import datetime, timezone

if __package__ in {None, ""}:
    # Allow direct execution while keeping absolute imports.
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from no_stall.research.sensors.scheduler_enqueue_record_schema_v01 import (
    ALLOWED_RUNTIME_MODES,
    SchedulerEnqueueRecord,
)
from no_stall.research.sensors.scheduler_execution_result_writer_v01 import (
    append_execution_results,
    load_execution_results,
)
from no_stall.research.sensors.scheduler_execution_manifest_writer_v01 import (
    SchedulerExecutionManifest,
    append_execution_manifest,
)
from no_stall.research.sensors.scheduler_queue_consumer_v01 import (
    consume_scheduler_queue,
    consume_scheduler_queue_record,
)
from no_stall.research.sensors.scheduler_queue_executor_adapter_v01 import (
    ACCEPTED_EXECUTOR_DECISION,
    FAILED_EXECUTOR_DECISION,
    SKIPPED_EXECUTOR_DECISION,
    SchedulerQueueExecutorDecision,
    adapt_queue_record_to_executor_candidate,
)
from no_stall.research.sensors.scheduler_queue_executor_v01 import (
    EXECUTED_STATUS,
    FAILED_EXECUTION_STATUS,
    SKIPPED_EXECUTION_STATUS,
    SchedulerQueueExecutionResult,
    execute_scheduler_queue_candidate,
)
from no_stall.research.sensors.scheduler_queue_writer_v01 import load_scheduler_enqueue_records


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run queue->execution-result pipeline.")
    parser.add_argument(
        "--runtime-mode",
        default="normal",
        choices=sorted(ALLOWED_RUNTIME_MODES),
        help="Runtime mode for consumer/executor/result sink.",
    )
    parser.add_argument(
        "--manifest-path",
        default="",
        help="Optional path to append execution manifest NDJSON.",
    )
    return parser.parse_args()


def _build_fixture_records() -> list[SchedulerEnqueueRecord]:
    return [
        SchedulerEnqueueRecord(
            request_id="req-final-runner-001",
            trace_id="trace-final-runner-001",
            scheduler_task_type="research.analyze_regression",
            target_locator={"experiment_id": "exp-final-runner-001"},
            status="queued",
            reason="accepted",
        ),
        SchedulerEnqueueRecord(
            request_id="req-final-runner-002",
            trace_id="trace-final-runner-002",
            scheduler_task_type="research.unknown_task",
            target_locator={"experiment_id": "exp-final-runner-002"},
            status="queued",
            reason="accepted",
        ),
        SchedulerEnqueueRecord(
            request_id="req-final-runner-003",
            trace_id="trace-final-runner-003",
            scheduler_task_type="research.ceiling_probe",
            target_locator={},
            status="queued",
            reason="accepted",
        ),
    ]


def _seed_queue_records_raw(queue_path: Path, records: list[SchedulerEnqueueRecord]) -> None:
    queue_path.parent.mkdir(parents=True, exist_ok=True)
    with queue_path.open("w", encoding="utf-8", newline="\n") as fh:
        for record in records:
            fh.write(json.dumps(record.to_dict(), ensure_ascii=False))
            fh.write("\n")


def _get_terminal_records_for_runtime_mode(
    queue_path: Path,
    runtime_mode: str,
) -> list[SchedulerEnqueueRecord]:
    records = load_scheduler_enqueue_records(queue_path)
    if runtime_mode == "normal":
        return [r for r in records if r.status in {"evaluated", "skipped", "failed"}]

    terminal: list[SchedulerEnqueueRecord] = []
    for record in records:
        transitioned, changed = consume_scheduler_queue_record(
            record,
            runtime_mode=runtime_mode,
            consumer_id="queue-consumer-projected-v01",
        )
        if changed and transitioned.status in {"evaluated", "skipped", "failed"}:
            terminal.append(transitioned)
    return terminal


def _decision_to_execution_result(
    record: SchedulerEnqueueRecord,
    decision: SchedulerQueueExecutorDecision,
    runtime_mode: str,
) -> SchedulerQueueExecutionResult:
    status = FAILED_EXECUTION_STATUS
    if decision.decision_status == SKIPPED_EXECUTOR_DECISION:
        status = SKIPPED_EXECUTION_STATUS
    elif decision.decision_status == FAILED_EXECUTOR_DECISION:
        status = FAILED_EXECUTION_STATUS

    return SchedulerQueueExecutionResult(
        status=status,
        reason=decision.reason,
        runtime_mode=runtime_mode,
        executor_id="scheduler_queue_executor_v01",
        candidate_id=f"no-candidate::{record.request_id}::{record.scheduler_task_type}",
        request_id=record.request_id,
        trace_id=record.trace_id,
        scheduler_task_type=record.scheduler_task_type,
        result_locator=None,
    )


def main() -> int:
    args = _parse_args()
    runtime_mode = args.runtime_mode
    started_at = datetime.now(timezone.utc)

    with TemporaryDirectory() as td:
        queue_path = Path(td) / "scheduler_queue.ndjson"
        result_path = Path(td) / "execution_results.ndjson"

        fixtures = _build_fixture_records()
        _seed_queue_records_raw(queue_path, fixtures)

        consume_result = consume_scheduler_queue(
            queue_path,
            runtime_mode=runtime_mode,
            consumer_id="queue-consumer-v01",
        )

        terminal_records = _get_terminal_records_for_runtime_mode(queue_path, runtime_mode)

        execution_results: list[SchedulerQueueExecutionResult] = []
        executor_processed = 0
        executor_executed = 0
        executor_skipped = 0
        executor_failed = 0

        for record in terminal_records:
            decision = adapt_queue_record_to_executor_candidate(record, runtime_mode=runtime_mode)
            executor_processed += 1

            if decision.decision_status == ACCEPTED_EXECUTOR_DECISION and decision.candidate is not None:
                execution = execute_scheduler_queue_candidate(
                    decision.candidate,
                    runtime_mode=runtime_mode,
                )
            else:
                execution = _decision_to_execution_result(record, decision, runtime_mode)

            execution_results.append(execution)
            if execution.status == EXECUTED_STATUS:
                executor_executed += 1
            elif execution.status == SKIPPED_EXECUTION_STATUS:
                executor_skipped += 1
            elif execution.status == FAILED_EXECUTION_STATUS:
                executor_failed += 1

        write_summary = append_execution_results(result_path, execution_results)
        loaded_results = load_execution_results(result_path)

    demo_ok = (
        consume_result.processed_count > 0
        and (consume_result.evaluated_count + consume_result.skipped_count + consume_result.failed_count)
        == consume_result.processed_count
        and executor_processed == consume_result.processed_count
        and (executor_executed + executor_skipped + executor_failed) == executor_processed
        and write_summary.processed_count == executor_processed
        and write_summary.written_count == len(loaded_results)
    )
    finished_at = datetime.now(timezone.utc)

    manifest = SchedulerExecutionManifest(
        runtime_mode=runtime_mode,
        started_at=started_at,
        finished_at=finished_at,
        seeded_count=len(fixtures),
        consumer_processed=consume_result.processed_count,
        consumer_evaluated=consume_result.evaluated_count,
        consumer_skipped=consume_result.skipped_count,
        consumer_failed=consume_result.failed_count,
        executor_processed=executor_processed,
        executor_executed=executor_executed,
        executor_skipped=executor_skipped,
        executor_failed=executor_failed,
        result_processed=write_summary.processed_count,
        result_written=write_summary.written_count,
        result_skipped_non_persistent_mode=write_summary.skipped_non_persistent_mode_count,
        result_failed_validation=write_summary.failed_validation_count,
        demo_ok=demo_ok,
    )

    if args.manifest_path:
        append_execution_manifest(Path(args.manifest_path), manifest)

    print(f"runtime_mode={runtime_mode}")
    print(f"seeded_count={len(fixtures)}")
    print(f"consumer_processed={consume_result.processed_count}")
    print(f"consumer_evaluated={consume_result.evaluated_count}")
    print(f"consumer_skipped={consume_result.skipped_count}")
    print(f"consumer_failed={consume_result.failed_count}")
    print(f"executor_processed={executor_processed}")
    print(f"executor_executed={executor_executed}")
    print(f"executor_skipped={executor_skipped}")
    print(f"executor_failed={executor_failed}")
    print(f"result_processed={write_summary.processed_count}")
    print(f"result_written={write_summary.written_count}")
    print(f"result_skipped_non_persistent_mode={write_summary.skipped_non_persistent_mode_count}")
    print(f"result_failed_validation={write_summary.failed_validation_count}")
    print(f"demo_ok={demo_ok}")
    return 0 if demo_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
