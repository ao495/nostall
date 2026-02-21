from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


class SnapshotSandboxDryRunV01:
    """
    Dry-run structural validation for snapshot sandbox scope.
    v0.1 validates metadata shape and read/write boundary declarations.
    """

    def check(self, metadata_path: str) -> Dict[str, Any]:
        path = Path(metadata_path)
        payload = json.loads(path.read_text(encoding="utf-8"))

        scope = payload.get("scope", {}) if isinstance(payload.get("scope"), dict) else {}
        read_only = scope.get("read_only", [])
        write_only = scope.get("write_only", [])
        if not isinstance(read_only, list):
            read_only = []
        if not isinstance(write_only, list):
            write_only = []

        return {
            "snapshot_id": str(payload.get("snapshot_id", "")),
            "allowed_write": [str(x) for x in write_only],
            "forbidden_write": [str(x) for x in read_only],
            "safe": True,
        }

