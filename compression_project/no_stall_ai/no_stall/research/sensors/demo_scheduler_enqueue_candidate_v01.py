from __future__ import annotations

import sys
from pathlib import Path

try:
    from no_stall.research.sensors.scheduler_core_consumer_schema_v01 import (
        SchedulerCoreConsumeRecord,
    )
    from no_stall.research.sensors.scheduler_enqueue_candidate_adapter_v01 import (
        adapt_core_consume_to_enqueue_candidate,
    )
except ModuleNotFoundError:
    repo_root = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(repo_root))
    from no_stall.research.sensors.scheduler_core_consumer_schema_v01 import (
        SchedulerCoreConsumeRecord,
    )
    from no_stall.research.sensors.scheduler_enqueue_candidate_adapter_v01 import (
        adapt_core_consume_to_enqueue_candidate,
    )


def _print_case(
    case_name: str,
    record: SchedulerCoreConsumeRecord,
    seen_request_ids=None,
    seen_trace_task_pairs=None,
) -> tuple[str, str]:
    candidate = adapt_core_consume_to_enqueue_candidate(
        record,
        seen_request_ids=seen_request_ids,
        seen_trace_task_pairs=seen_trace_task_pairs,
    )

    print(f"case={case_name}")
    print(f"request_id={record.request_id}")
    print(f"trace_id={record.trace_id}")
    print(f"input_task_type={record.scheduler_task_type}")
    print(f"enqueue_candidate_status={candidate.status}")
    print(f"reason={candidate.reason}")
    print()
    return candidate.status, candidate.reason


def main() -> int:
    accepted_analyze = SchedulerCoreConsumeRecord(
        input_id="input-001",
        core_consume_id="core-001",
        request_id="req-001",
        trace_id="trace-001",
        scheduler_task_type="research.analyze_regression",
        status="accepted",
        reason="accepted",
        payload={"payload": {"experiment_id": "exp-001"}},
    )
    accepted_ceiling = SchedulerCoreConsumeRecord(
        input_id="input-002",
        core_consume_id="core-002",
        request_id="req-002",
        trace_id="trace-002",
        scheduler_task_type="research.ceiling_probe",
        status="accepted",
        reason="accepted",
        payload={"payload": {"result_path": "C:/demo/result.json"}},
    )
    skipped_unsupported = SchedulerCoreConsumeRecord(
        input_id="input-003",
        core_consume_id="core-003",
        request_id="req-003",
        trace_id="trace-003",
        scheduler_task_type="research.unknown_task",
        status="accepted",
        reason="accepted",
        payload={"payload": {"experiment_id": "exp-003"}},
    )
    skipped_duplicate_request = SchedulerCoreConsumeRecord(
        input_id="input-004",
        core_consume_id="core-004",
        request_id="req-dup-001",
        trace_id="trace-004",
        scheduler_task_type="research.analyze_regression",
        status="accepted",
        reason="accepted",
        payload={"payload": {"experiment_id": "exp-004"}},
    )
    failed_missing_locator = SchedulerCoreConsumeRecord(
        input_id="input-005",
        core_consume_id="core-005",
        request_id="req-005",
        trace_id="trace-005",
        scheduler_task_type="research.analyze_regression",
        status="accepted",
        reason="accepted",
        payload={"payload": {}},
    )

    s1, r1 = _print_case("accepted_analyze_regression", accepted_analyze)
    s2, r2 = _print_case("accepted_ceiling_probe", accepted_ceiling)
    s3, r3 = _print_case("skipped_unsupported_task", skipped_unsupported)
    s4, r4 = _print_case(
        "skipped_duplicate_request",
        skipped_duplicate_request,
        seen_request_ids={"req-dup-001"},
    )
    s5, r5 = _print_case("failed_missing_locator", failed_missing_locator)

    demo_ok = (
        s1 == "accepted"
        and r1 == "accepted"
        and s2 == "accepted"
        and r2 == "accepted"
        and s3 == "skipped"
        and r3 == "unsupported_task"
        and s4 == "skipped"
        and r4 == "duplicate_request"
        and s5 == "failed"
        and r5 == "missing_target_locator"
    )
    print(f"demo_ok={demo_ok}")
    return 0 if demo_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
