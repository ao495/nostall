from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List


class SnapshotManagerV01:
    """Create/list/restore snapshots for scheduler and parallel-decision artifacts."""

    def __init__(self, base_dir: str = "no_stall/snapshots") -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def create_snapshot(
        self,
        src_paths: Iterable[str | Path],
        *,
        tag: str | None = None,
        metadata: Dict[str, Any] | None = None,
    ) -> str:
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
        name = f"{stamp}_{tag}" if tag else stamp
        snap_dir = self.base_dir / name
        snap_dir.mkdir(parents=True, exist_ok=True)

        copied: List[str] = []
        for raw in src_paths:
            src = Path(raw)
            if not src.exists():
                continue
            dest = snap_dir / src.name
            if src.is_dir():
                shutil.copytree(src, dest, dirs_exist_ok=True)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
            copied.append(src.name)

        meta = dict(metadata or {})
        meta.update(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "snapshot_id": name,
                "files": copied,
                "version": "v0.1",
            }
        )
        (snap_dir / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        return str(snap_dir)

    def list_snapshots(self) -> List[str]:
        return sorted([p.name for p in self.base_dir.iterdir() if p.is_dir()])

    def restore_snapshot(self, snapshot_id: str, dest_dir: str | Path) -> str:
        src = self.base_dir / snapshot_id
        if not src.exists() or not src.is_dir():
            raise FileNotFoundError(f"snapshot not found: {snapshot_id}")
        dst = Path(dest_dir)
        dst.mkdir(parents=True, exist_ok=True)
        for item in src.iterdir():
            if item.name == "metadata.json":
                continue
            target = dst / item.name
            if item.is_dir():
                shutil.copytree(item, target, dirs_exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, target)
        return str(dst)

