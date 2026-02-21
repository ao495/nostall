from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import _load_snapshot_sync_meta


def test_load_snapshot_sync_meta_prefers_sync_result(tmp_path: Path) -> None:
    snap_root = tmp_path / "snapshots"
    s1 = snap_root / "2026-02-20_00-00-00_parallel_decision"
    s2 = snap_root / "2026-02-20_00-10-00_parallel_decision"
    s1.mkdir(parents=True, exist_ok=True)
    s2.mkdir(parents=True, exist_ok=True)

    result_json = tmp_path / "sync.json"
    result_json.write_text(
        json.dumps(
            {
                "status": "pushed",
                "commit": "abcdef1234567890",
                "snapshot_dir": str(s1),
            }
        ),
        encoding="utf-8",
    )

    meta = _load_snapshot_sync_meta(snap_root, result_json)
    assert meta["latest_sync_status"] == "pushed"
    assert meta["latest_commit_hash"] == "abcdef1"
    # snapshot_dir from sync result has higher priority for display traceability.
    assert meta["latest_snapshot_id"] == s1.name
    assert meta["generation_count"] == 2

