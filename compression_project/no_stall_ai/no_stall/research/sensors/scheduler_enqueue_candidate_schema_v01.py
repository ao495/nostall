from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from uuid import uuid4


schema_version = "0.1.0"

ALLOWED_ENQUEUE_CANDIDATE_STATUSES = {
    "accepted",
    "skipped",
    "failed",
}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


def _normalize_status(status: str) -> str:
    if status in ALLOWED_ENQUEUE_CANDIDATE_STATUSES:
        return status
    return "failed"


@dataclass
class SchedulerEnqueueCandidateRecord:
    core_consume_id: str
    request_id: str
    scheduler_task_type: str
    status: str
    reason: str
    enqueue_candidate_id: str = field(default_factory=lambda: str(uuid4()))
    trace_id: Optional[str] = None
    payload: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)
    schema_version: str = schema_version

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "enqueue_candidate_id": self.enqueue_candidate_id,
            "core_consume_id": self.core_consume_id,
            "request_id": self.request_id,
            "trace_id": self.trace_id,
            "scheduler_task_type": self.scheduler_task_type,
            "status": _normalize_status(self.status),
            "reason": self.reason,
            "payload": dict(self.payload),
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SchedulerEnqueueCandidateRecord":
        payload_data = data.get("payload") or {}
        return cls(
            core_consume_id=str(data["core_consume_id"]),
            request_id=str(data["request_id"]),
            scheduler_task_type=str(data["scheduler_task_type"]),
            status=_normalize_status(str(data.get("status", "failed"))),
            reason=str(data.get("reason", "")),
            enqueue_candidate_id=str(data.get("enqueue_candidate_id", uuid4())),
            trace_id=data.get("trace_id"),
            payload=dict(payload_data),
            created_at=_parse_timestamp(str(data.get("created_at", _utc_now().isoformat()))),
            schema_version=str(data.get("schema_version", schema_version)),
        )


__all__ = [
    "schema_version",
    "ALLOWED_ENQUEUE_CANDIDATE_STATUSES",
    "SchedulerEnqueueCandidateRecord",
]
