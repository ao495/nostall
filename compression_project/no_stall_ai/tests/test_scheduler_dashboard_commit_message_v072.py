from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_dashboard_renders_commit_message_from_sync_result(tmp_path: Path) -> None:
    sync_result = tmp_path / "github_sync_result_v01.json"
    sync_result.write_text(
        json.dumps(
            {
                "status": "pushed",
                "commit": "abcdef1234567",
                "commit_message": "snapshot: 2026-02-20 (phase=converging, eq=0.620)",
                "snapshot_dir": str(tmp_path / "snapshots" / "snap_001"),
            }
        ),
        encoding="utf-8",
    )

    out_html = tmp_path / "dashboard.html"
    build_scheduler_dashboard(
        github_sync_result_json=sync_result,
        snapshot_store_dir=tmp_path / "snapshots",
        output_html=out_html,
    )
    html = out_html.read_text(encoding="utf-8")
    assert "latest_commit_message" in html
    assert "snapshot: 2026-02-20 (phase=converging, eq=0.620)" in html


def test_dashboard_commit_message_fallback_when_missing(tmp_path: Path) -> None:
    sync_result = tmp_path / "github_sync_result_v01.json"
    sync_result.write_text(json.dumps({"status": "no_changes"}), encoding="utf-8")

    out_html = tmp_path / "dashboard.html"
    build_scheduler_dashboard(
        github_sync_result_json=sync_result,
        snapshot_store_dir=tmp_path / "snapshots",
        output_html=out_html,
    )
    html = out_html.read_text(encoding="utf-8")
    assert "(no commit)" in html

