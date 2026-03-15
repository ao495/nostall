from __future__ import annotations

import sys
from pathlib import Path

try:
    from no_stall.research.sensors.consume_to_scheduler_input_adapter_v01 import SchedulerInputRecord
    from no_stall.research.sensors.scheduler_core_consumer_v01 import consume_scheduler_input
except ModuleNotFoundError:
    repo_root = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(repo_root))
    from no_stall.research.sensors.consume_to_scheduler_input_adapter_v01 import SchedulerInputRecord
    from no_stall.research.sensors.scheduler_core_consumer_v01 import consume_scheduler_input


def _print_case(
    case_name: str,
    record: SchedulerInputRecord,
    seen_request_ids=None,
    seen_trace_task_pairs=None,
) -> tuple[str, str]:
    core_consume = consume_scheduler_input(
        record,
        seen_request_ids=seen_request_ids,
        seen_trace_task_pairs=seen_trace_task_pairs,
    )
    print(f"case={case_name}")
    print(f"request_id={record.request_id}")
    print(f"trace_id={record.trace_id}")
    print(f"input_task_type={record.scheduler_task_type}")
    print(f"core_consume_status={core_consume.status}")
    print(f"reason={core_consume.reason}")
    print()
    return core_consume.status, core_consume.reason


def main() -> int:
    accepted_analyze = SchedulerInputRecord(
        scheduler_task_type="research.analyze_regression",
        priority="high",
        payload={"experiment_id": "exp-001"},
        request_id="req-001",
        source_consume_id="consume-001",
        trace_id="trace-001",
        input_id="input-001",
    )
    accepted_ceiling = SchedulerInputRecord(
        scheduler_task_type="research.ceiling_probe",
        priority="medium",
        payload={"result_path": "C:/demo/result.json"},
        request_id="req-002",
        source_consume_id="consume-002",
        trace_id="trace-002",
        input_id="input-002",
    )
    skipped_unsupported = SchedulerInputRecord(
        scheduler_task_type="research.unknown_task",
        priority="low",
        payload={"experiment_id": "exp-003"},
        request_id="req-003",
        source_consume_id="consume-003",
        trace_id="trace-003",
        input_id="input-003",
    )
    skipped_duplicate_request = SchedulerInputRecord(
        scheduler_task_type="research.analyze_regression",
        priority="high",
        payload={"experiment_id": "exp-004"},
        request_id="req-dup-001",
        source_consume_id="consume-004",
        trace_id="trace-004",
        input_id="input-004",
    )
    failed_missing_locator = SchedulerInputRecord(
        scheduler_task_type="research.analyze_regression",
        priority="high",
        payload={},
        request_id="req-005",
        source_consume_id="consume-005",
        trace_id="trace-005",
        input_id="input-005",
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
