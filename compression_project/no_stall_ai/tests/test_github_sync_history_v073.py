from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.driver.github_sync_v01 import GitHubSyncV01


def test_sync_appends_history_on_skipped(tmp_path: Path) -> None:
    store = tmp_path / "snapshots"
    snap = store / "2026-02-20_00-00-00_parallel_decision"
    snap.mkdir(parents=True, exist_ok=True)
    (snap / "metadata.json").write_text(json.dumps({"phase": "converging"}), encoding="utf-8")

    history = tmp_path / "github" / "state" / "github_sync_history.jsonl"
    sync = GitHubSyncV01(
        snapshot_store_dir=str(store),
        history_jsonl_path=str(history),
        repo_url="",  # force skipped
        branch="main",
        local_repo_dir=str(tmp_path / "repo"),
    )
    result = sync.push_latest()
    assert result["status"] == "skipped"
    assert history.exists()
    rows = [json.loads(x) for x in history.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 1
    assert rows[0]["status"] == "skipped"
    assert rows[0]["snapshot_id"] == snap.name

