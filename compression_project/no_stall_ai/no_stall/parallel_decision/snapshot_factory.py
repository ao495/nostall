from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


class SnapshotFactoryV01:
    """
    Snapshot OS auto generator (v0.1).
    - Generates isolated snapshots: design / implement / test
    - Adds metadata.json to each snapshot
    - Restricts write scope to snapshot-local sandbox directory
    """

    SNAPSHOT_TYPES = ("design", "implement", "test")

    def __init__(self, base_dir: str = "no_stall/snapshots_v01") -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def generate_all(self, parent_state: str = "main") -> Dict[str, Dict[str, Any]]:
        snapshots: Dict[str, Dict[str, Any]] = {}
        for snapshot_type in self.SNAPSHOT_TYPES:
            snapshots[snapshot_type] = self._generate_one(snapshot_type, parent_state)
        return snapshots

    def _generate_one(self, snapshot_type: str, parent_state: str) -> Dict[str, Any]:
        snapshot_id = f"snap_{snapshot_type}_{uuid.uuid4().hex[:8]}"
        snapshot_dir = self.base_dir / snapshot_id
        snapshot_dir.mkdir(parents=True, exist_ok=True)

        sandbox_dir = snapshot_dir / "sandbox"
        sandbox_dir.mkdir(parents=True, exist_ok=True)

        metadata = {
            "snapshot_id": snapshot_id,
            "type": snapshot_type,
            "parent": parent_state,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "sandbox_path": str(sandbox_dir),
            "scope": {
                "read_only": ["no_stall"],
                "write_only": [str(sandbox_dir)],
            },
            "version": "v0.1",
        }

        metadata_path = snapshot_dir / "metadata.json"
        metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

        return {"id": snapshot_id, "path": str(snapshot_dir), "metadata": metadata}

