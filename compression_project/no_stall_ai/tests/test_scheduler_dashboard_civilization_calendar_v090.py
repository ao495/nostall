from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import _build_civilization_calendar_cells


def test_civilization_calendar_uses_latest_30_rows(tmp_path: Path) -> None:
    snap_root = tmp_path / "snapshots"
    rows = []
    for i in range(35):
        sid = f"snap_{i:02d}"
        sdir = snap_root / sid
        sdir.mkdir(parents=True, exist_ok=True)
        phase = "stable" if i % 3 == 0 else ("converging" if i % 3 == 1 else "exploring")
        (sdir / "metadata.json").write_text(json.dumps({"phase": phase}), encoding="utf-8")
        status = "pushed" if i % 2 == 0 else "no_changes"
        rows.append(
            {
                "timestamp": f"2026-02-{(i % 28) + 1:02d}T00:00:00+00:00",
                "status": status,
                "snapshot_id": sid,
            }
        )
    html = _build_civilization_calendar_cells(rows, snap_root, days=30)
    assert html.count("civ-cal-cell") == 30


def test_civilization_calendar_unknown_fallback(tmp_path: Path) -> None:
    rows = [{"timestamp": "2026-02-20T00:00:00+00:00", "status": "unknown", "snapshot_id": ""}]
    html = _build_civilization_calendar_cells(rows, tmp_path / "snapshots", days=30)
    assert "civ-heat-unknown" in html
    assert "civ-cal-cell" in html

