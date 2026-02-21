from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_calendar_days_cli_parameter_reflected_in_output(tmp_path: Path) -> None:
    snap_root = tmp_path / "snapshots"
    history_path = tmp_path / "github_sync_history.jsonl"

    rows = []
    for i in range(100):
        sid = f"snap_{i:03d}"
        sdir = snap_root / sid
        sdir.mkdir(parents=True, exist_ok=True)
        phase = "stable" if i % 2 == 0 else "converging"
        (sdir / "metadata.json").write_text(json.dumps({"phase": phase}), encoding="utf-8")
        status = "pushed" if i % 3 else "no_changes"
        rows.append(
            {
                "timestamp": f"2026-02-{(i % 28) + 1:02d}T00:00:00+00:00",
                "status": status,
                "snapshot_id": sid,
            }
        )
    history_path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")

    out_html = tmp_path / "dashboard.html"
    build_scheduler_dashboard(
        github_sync_history_jsonl=history_path,
        snapshot_store_dir=snap_root,
        calendar_days=90,
        output_html=out_html,
    )

    html = out_html.read_text(encoding="utf-8")
    assert "Civilization Calendar (last 90 days)" in html
    assert html.count("class='civ-cal-cell ") == 90
