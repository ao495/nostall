from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from uuid import uuid4


schema_version = "0.1.0"

ALLOWED_QUEUE_STATUSES = {
    "pending_approval",
    "approved",
    "rejected",
    "queued",
}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


def _normalize_status(status: str) -> str:
    if status in ALLOWED_QUEUE_STATUSES:
        return status
    return "pending_approval"


@dataclass
class ActionQueueRecord:
    action_id: str
    action_type: str
    priority: str
    queue_id: str = field(default_factory=lambda: str(uuid4()))
    trace_id: Optional[str] = None
    status: str = "pending_approval"
    requires_human_approval: bool = True
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    payload: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)
    schema_version: str = schema_version

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "queue_id": self.queue_id,
            "action_id": self.action_id,
            "trace_id": self.trace_id,
            "action_type": self.action_type,
            "priority": self.priority,
            "status": _normalize_status(self.status),
            "requires_human_approval": self.requires_human_approval,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at.isoformat() if self.approved_at is not None else None,
            "payload": dict(self.payload),
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ActionQueueRecord":
        payload_data = data.get("payload") or {}
        approved_at_raw = data.get("approved_at")
        approved_at = None
        if isinstance(approved_at_raw, str) and approved_at_raw:
            approved_at = _parse_timestamp(approved_at_raw)

        return cls(
            action_id=str(data["action_id"]),
            action_type=str(data["action_type"]),
            priority=str(data["priority"]),
            queue_id=str(data.get("queue_id", uuid4())),
            trace_id=data.get("trace_id"),
            status=_normalize_status(str(data.get("status", "pending_approval"))),
            requires_human_approval=bool(data.get("requires_human_approval", True)),
            approved_by=data.get("approved_by"),
            approved_at=approved_at,
            payload=dict(payload_data),
            created_at=_parse_timestamp(str(data.get("created_at", _utc_now().isoformat()))),
            schema_version=str(data.get("schema_version", schema_version)),
        )


__all__ = [
    "schema_version",
    "ALLOWED_QUEUE_STATUSES",
    "ActionQueueRecord",
]
