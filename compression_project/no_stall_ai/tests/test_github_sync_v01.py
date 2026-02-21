from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.driver.github_sync_v01 import GitHubSyncV01


def _make_snapshot(base: Path, name: str, *, phase: str = "converging", eq: float = 0.6) -> Path:
    snap = base / name
    snap.mkdir(parents=True, exist_ok=True)
    (snap / "metadata.json").write_text(
        json.dumps(
            {
                "snapshot_id": name,
                "phase": phase,
                "equilibrium_score": eq,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return snap


def test_push_latest_skips_without_repo_url(tmp_path: Path) -> None:
    store = tmp_path / "snapshots"
    _make_snapshot(store, "2026-02-20_00-00-00_parallel_decision")

    sync = GitHubSyncV01(
        snapshot_store_dir=str(store),
        repo_url="",
        branch="main",
        local_repo_dir=str(tmp_path / "repo"),
    )
    result = sync.push_latest()

    assert result["status"] == "skipped"
    assert result["reason"] == "missing_repo_url"
    assert result["pushed"] is False


def test_find_latest_snapshot_by_mtime(tmp_path: Path) -> None:
    store = tmp_path / "snapshots"
    first = _make_snapshot(store, "snap_a")
    second = _make_snapshot(store, "snap_b")

    # Ensure second is latest by touching it last.
    marker = second / "latest.marker"
    marker.write_text("x", encoding="utf-8")

    sync = GitHubSyncV01(
        snapshot_store_dir=str(store),
        repo_url="https://example.invalid/repo.git",
        branch="main",
        local_repo_dir=str(tmp_path / "repo"),
    )
    latest = sync._find_latest_snapshot()

    assert latest is not None
    assert latest.name == second.name
    assert latest != first

