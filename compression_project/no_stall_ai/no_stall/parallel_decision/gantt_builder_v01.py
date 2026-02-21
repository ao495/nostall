from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


class GanttBuilderV01:
    """
    Build a minimal Gantt task list from snapshot metadata.
    v0.1 order is fixed: design -> implement -> test.
    """

    ORDER = ("design", "implement", "test")

    def __init__(self, out_dir: str = "no_stall/parallel_decision/output") -> None:
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)

    def build(self, snapshots: Dict[str, Dict[str, Any]]) -> str:
        tasks: List[Dict[str, Any]] = []
        now = datetime.now(timezone.utc).isoformat()

        for idx, snapshot_type in enumerate(self.ORDER):
            snap = snapshots[snapshot_type]
            metadata = snap.get("metadata", {})
            depends_on = self.ORDER[idx - 1] if idx > 0 else None
            tasks.append(
                {
                    "task_name": f"{snapshot_type}_snapshot",
                    "snapshot_id": str(metadata.get("snapshot_id", "")),
                    "type": snapshot_type,
                    "start": now,
                    "duration_estimate": self._estimate_duration(snapshot_type),
                    "depends_on": depends_on,
                    "sandbox": str(metadata.get("sandbox_path", "")),
                }
            )

        out_path = self.out_dir / "gantt_v01.json"
        out_path.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")
        return str(out_path)

    @staticmethod
    def _estimate_duration(snapshot_type: str) -> int:
        if snapshot_type == "design":
            return 1
        if snapshot_type == "implement":
            return 2
        if snapshot_type == "test":
            return 1
        return 1

