import json
from datetime import datetime, timezone
from pathlib import Path

from .mini_types import XPPacket

LOG_PATH = Path("xp_log.jsonl")


def log_xp(
    xp_packet: XPPacket,
    *,
    goal_id: str,
    subtask_id: str,
    contribution_ratio: float,
    status: str,
    timed_out: bool,
    trace_ref: str,
) -> None:
    record = {
        **xp_packet.__dict__,
        "ts": datetime.now(timezone.utc).isoformat(),
        "goal_id": goal_id,
        "subtask_id": subtask_id,
        "contribution_ratio": contribution_ratio,
        "status": status,
        "timed_out": timed_out,
        "trace_ref": trace_ref,
    }
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def log_code_task_xp(
    *,
    goal_id: str,
    mini_id: str,
    xp_delta: float,
    contribution_ratio: float,
    status: str,
    timed_out: bool,
    trace_ref: str,
) -> None:
    record = {
        "problem_id": f"{goal_id}-{mini_id}",
        "mini_id": mini_id,
        "success": 1.0 if status == "SUCCESS" else 0.0,
        "reuse": 0,
        "generalize": 0,
        "xp_delta": xp_delta,
        "ts": datetime.now(timezone.utc).isoformat(),
        "goal_id": goal_id,
        "status": status,
        "timed_out": timed_out,
        "trace_ref": trace_ref,
        "contribution_ratio": contribution_ratio,
        "code_task": True,
    }
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
