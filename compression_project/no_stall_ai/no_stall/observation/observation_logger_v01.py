from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_LOG_PATH = Path("logs/observation_log_v01.jsonl")


class ObservationLoggerV01:
    """
    Append-only JSONL observation log.

    Existing state, judge, and pipeline contracts are not changed here.
    """

    def __init__(self, log_path: Path = DEFAULT_LOG_PATH) -> None:
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def log(
        self,
        run_id: str,
        step: int,
        input_id: str,
        state: dict[str, Any],
        judge_result: dict[str, Any],
        exception_message: str | None = None,
    ) -> dict[str, Any]:
        entry = {
            "run_id": run_id,
            "step": step,
            "input_id": input_id,
            "status": state.get("status", "blocked"),
            "decision": judge_result.get("decision", "ng"),
            "reason_code": judge_result.get("reason_code", "unknown"),
            "confidence": judge_result.get("confidence", 0.0),
            "progress": state.get("progress", 0.0),
            "error_count": len(state.get("error_log", [])),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "exception_message": exception_message,
        }
        self._append(entry)
        return entry

    def log_exception(
        self,
        run_id: str,
        step: int,
        input_id: str,
        state: dict[str, Any],
        exc: Exception,
    ) -> dict[str, Any]:
        entry = {
            "run_id": run_id,
            "step": step,
            "input_id": input_id,
            "status": state.get("status", "blocked"),
            "decision": "ng",
            "reason_code": "exception",
            "confidence": 0.0,
            "progress": state.get("progress", 0.0),
            "error_count": len(state.get("error_log", [])),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "exception_message": f"{type(exc).__name__}: {str(exc)}",
        }
        self._append(entry)
        return entry

    def _append(self, entry: dict[str, Any]) -> None:
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
