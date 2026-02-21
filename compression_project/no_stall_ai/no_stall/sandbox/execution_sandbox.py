from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from uuid import uuid4


@dataclass
class SandboxPaths:
    session_dir: Path
    work_dir: Path
    manifest_path: Path


class ExecutionSandboxV01:
    """
    Execution sandbox for safe write operations.

    Workflow:
      1) compute everything under sandbox work dir
      2) copy/promote outputs to target dirs only on success
      3) on exception, discard work dir without touching targets
    """

    def __init__(
        self,
        *,
        runtime_root: str = "no_stall/sandbox/runtime",
        tag: str = "run",
        cleanup_on_exit: bool = True,
    ) -> None:
        self.runtime_root = Path(runtime_root)
        self.runtime_root.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        self.session_id = f"{tag}_{stamp}_{uuid4().hex[:8]}"
        self.paths = SandboxPaths(
            session_dir=self.runtime_root / self.session_id,
            work_dir=self.runtime_root / self.session_id / "work",
            manifest_path=self.runtime_root / self.session_id / "manifest.json",
        )
        self.cleanup_on_exit = bool(cleanup_on_exit)
        self._committed = False
        self._entered = False

    def __enter__(self) -> "ExecutionSandboxV01":
        self.paths.work_dir.mkdir(parents=True, exist_ok=True)
        self._write_manifest(status="entered")
        self._entered = True
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        if exc is not None:
            self._write_manifest(status="rolled_back", error=str(exc))
            self._committed = False
        else:
            status = "committed" if self._committed else "closed_without_commit"
            self._write_manifest(status=status)

        if self.cleanup_on_exit and self.paths.session_dir.exists():
            shutil.rmtree(self.paths.session_dir, ignore_errors=True)
        return False

    @property
    def work_dir(self) -> Path:
        return self.paths.work_dir

    @property
    def session_dir(self) -> Path:
        return self.paths.session_dir

    @property
    def committed(self) -> bool:
        return self._committed

    def promote_tree(self, src_dir: Path, dst_dir: Path) -> None:
        if not self._entered:
            raise RuntimeError("sandbox not entered")
        src = Path(src_dir)
        dst = Path(dst_dir)
        if not src.exists():
            raise FileNotFoundError(f"source tree not found: {src}")
        dst.mkdir(parents=True, exist_ok=True)
        for item in src.rglob("*"):
            rel = item.relative_to(src)
            target = dst / rel
            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, target)
        self._committed = True

    def _write_manifest(self, *, status: str, error: Optional[str] = None) -> None:
        payload = {
            "session_id": self.session_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "runtime_root": str(self.runtime_root),
            "session_dir": str(self.paths.session_dir),
            "work_dir": str(self.paths.work_dir),
            "status": status,
            "committed": self._committed,
        }
        if error:
            payload["error"] = error
        self.paths.session_dir.mkdir(parents=True, exist_ok=True)
        self.paths.manifest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

