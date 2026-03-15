from __future__ import annotations

from no_stall.research.sensors.action_queue_schema_v01 import ActionQueueRecord
from no_stall.research.sensors.scheduler_queue_schema_v01 import SchedulerRoutingRecord


ACTION_TO_TASK_TYPE = {
    "analyze_regression": "research.analyze_regression",
    "suggest_ceiling_probe": "research.ceiling_probe",
}


def should_route_queue_record(record: ActionQueueRecord) -> bool:
    if record.action_type not in ACTION_TO_TASK_TYPE:
        return False
    if record.status != "approved":
        return False
    if not record.requires_human_approval:
        return False
    if not record.approved_by or not record.approved_by.strip():
        return False
    if record.approved_at is None:
        return False
    return True


def build_scheduler_routing_record(record: ActionQueueRecord) -> SchedulerRoutingRecord:
    scheduler_task_type = ACTION_TO_TASK_TYPE[record.action_type]
    payload = {
        "experiment_id": (record.payload or {}).get("experiment_id"),
        "result_path": (record.payload or {}).get("result_path"),
        "flags": dict((record.payload or {}).get("flags") or {}),
        "metrics": dict((record.payload or {}).get("metrics") or {}),
        "delta_vs_prev": dict((record.payload or {}).get("delta_vs_prev") or {}),
        "source_action_type": record.action_type,
        "source_event_id": (record.payload or {}).get("source_event_id"),
        "approved_by": record.approved_by,
        "approved_at": record.approved_at.isoformat() if record.approved_at else None,
    }
    return SchedulerRoutingRecord(
        queue_id=record.queue_id,
        action_id=record.action_id,
        action_type=record.action_type,
        scheduler_task_type=scheduler_task_type,
        priority=record.priority,
        trace_id=record.trace_id,
        status="routed",
        payload=payload,
    )


def route_queue_to_scheduler(records: list[ActionQueueRecord]) -> list[SchedulerRoutingRecord]:
    routed: list[SchedulerRoutingRecord] = []
    seen_keys: set[tuple[str, str]] = set()

    for record in records:
        if not should_route_queue_record(record):
            continue
        dedup_key = (str(record.trace_id or ""), record.action_type)
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)
        routed.append(build_scheduler_routing_record(record))
    return routed


__all__ = [
    "ACTION_TO_TASK_TYPE",
    "should_route_queue_record",
    "build_scheduler_routing_record",
    "route_queue_to_scheduler",
]
