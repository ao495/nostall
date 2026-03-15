from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from no_stall.research.sensors.action_queue_schema_v01 import ActionQueueRecord
    from no_stall.research.sensors.queue_to_scheduler_router_v01 import route_queue_to_scheduler
except ModuleNotFoundError:
    repo_root = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(repo_root))
    from no_stall.research.sensors.action_queue_schema_v01 import ActionQueueRecord
    from no_stall.research.sensors.queue_to_scheduler_router_v01 import route_queue_to_scheduler


def _approved_at() -> datetime:
    return datetime.now(timezone.utc)


def _build_records() -> list[ActionQueueRecord]:
    return [
        ActionQueueRecord(
            queue_id="q-001",
            action_id="a-001",
            action_type="analyze_regression",
            priority="high",
            trace_id="trace-001",
            status="approved",
            requires_human_approval=True,
            approved_by="reviewer_a",
            approved_at=_approved_at(),
            payload={"experiment_id": "exp-001"},
        ),
        ActionQueueRecord(
            queue_id="q-002",
            action_id="a-002",
            action_type="suggest_ceiling_probe",
            priority="medium",
            trace_id="trace-002",
            status="approved",
            requires_human_approval=True,
            approved_by="reviewer_b",
            approved_at=_approved_at(),
            payload={"experiment_id": "exp-002"},
        ),
        ActionQueueRecord(
            queue_id="q-003",
            action_id="a-003",
            action_type="suggest_ceiling_probe",
            priority="medium",
            trace_id="trace-003",
            status="pending_approval",
            requires_human_approval=True,
            payload={"experiment_id": "exp-003"},
        ),
        # Duplicate by (trace_id, action_type): should be deduped.
        ActionQueueRecord(
            queue_id="q-004",
            action_id="a-004",
            action_type="analyze_regression",
            priority="high",
            trace_id="trace-001",
            status="approved",
            requires_human_approval=True,
            approved_by="reviewer_c",
            approved_at=_approved_at(),
            payload={"experiment_id": "exp-001"},
        ),
    ]


def main() -> int:
    records = _build_records()
    routed = route_queue_to_scheduler(records)

    input_action_types = [record.action_type for record in records]
    input_statuses = [record.status for record in records]
    routed_count = len(routed)
    scheduler_task_types = [record.scheduler_task_type for record in routed]
    routing_statuses = [record.status for record in routed]

    print(f"input_action_types={input_action_types}")
    print(f"input_statuses={input_statuses}")
    print(f"routed_count={routed_count}")
    print(f"scheduler_task_types={scheduler_task_types}")
    print(f"routing_statuses={routing_statuses}")

    expected_tasks = {"research.analyze_regression", "research.ceiling_probe"}
    task_ok = set(scheduler_task_types) == expected_tasks
    statuses_ok = all(status == "routed" for status in routing_statuses)
    dedup_ok = scheduler_task_types.count("research.analyze_regression") == 1
    count_ok = routed_count == 2
    demo_ok = task_ok and statuses_ok and dedup_ok and count_ok
    print(f"demo_ok={demo_ok}")
    return 0 if demo_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
