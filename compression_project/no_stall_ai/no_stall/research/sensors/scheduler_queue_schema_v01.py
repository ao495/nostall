from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from uuid import uuid4


schema_version = "0.1.0"

ALLOWED_ROUTING_STATUSES = {
    "routed",
    "skipped",
}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


def _normalize_status(status: str) -> str:
    if status in ALLOWED_ROUTING_STATUSES:
        return status
    return "skipped"


@dataclass
class SchedulerRoutingRecord:
    queue_id: str
    action_id: str
    action_type: str
    scheduler_task_type: str
    priority: str
    routing_id: str = field(default_factory=lambda: str(uuid4()))
    trace_id: Optional[str] = None
    status: str = "routed"
    payload: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)
    schema_version: str = schema_version

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "routing_id": self.routing_id,
            "queue_id": self.queue_id,
            "action_id": self.action_id,
            "trace_id": self.trace_id,
            "action_type": self.action_type,
            "scheduler_task_type": self.scheduler_task_type,
            "priority": self.priority,
            "status": _normalize_status(self.status),
            "payload": dict(self.payload),
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SchedulerRoutingRecord":
        payload_data = data.get("payload") or {}
        return cls(
            queue_id=str(data["queue_id"]),
            action_id=str(data["action_id"]),
            action_type=str(data["action_type"]),
            scheduler_task_type=str(data["scheduler_task_type"]),
            priority=str(data["priority"]),
            routing_id=str(data.get("routing_id", uuid4())),
            trace_id=data.get("trace_id"),
            status=_normalize_status(str(data.get("status", "routed"))),
            payload=dict(payload_data),
            created_at=_parse_timestamp(str(data.get("created_at", _utc_now().isoformat()))),
            schema_version=str(data.get("schema_version", schema_version)),
        )


__all__ = [
    "schema_version",
    "ALLOWED_ROUTING_STATUSES",
    "SchedulerRoutingRecord",
]
