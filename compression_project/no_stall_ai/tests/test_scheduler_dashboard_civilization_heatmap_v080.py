from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import (
    _build_civilization_heatmap_cells,
    _civilization_heat_class,
)


def test_civilization_heat_class_matrix_basic() -> None:
    assert _civilization_heat_class("stable", "pushed") == "civ-heat-stable-pushed"
    assert _civilization_heat_class("converging", "no_changes") == "civ-heat-converging-nochanges"
    assert _civilization_heat_class("exploring", "skipped") == "civ-heat-exploring-skipped"
    assert _civilization_heat_class("unknown", "unknown") == "civ-heat-unknown"


def test_build_civilization_heatmap_cells_reads_phase_from_snapshot_metadata(tmp_path: Path) -> None:
    snap_root = tmp_path / "snapshots"
    s1 = snap_root / "snap_001"
    s2 = snap_root / "snap_002"
    s1.mkdir(parents=True, exist_ok=True)
    s2.mkdir(parents=True, exist_ok=True)
    (s1 / "metadata.json").write_text(json.dumps({"phase": "stable"}), encoding="utf-8")
    (s2 / "metadata.json").write_text(json.dumps({"phase": "exploring"}), encoding="utf-8")

    sync_rows = [
        {"timestamp": "2026-02-20T00:00:00+00:00", "status": "pushed", "snapshot_id": "snap_001"},
        {"timestamp": "2026-02-21T00:00:00+00:00", "status": "skipped", "snapshot_id": "snap_002"},
    ]
    html = _build_civilization_heatmap_cells(sync_rows, snap_root, days=7)
    assert "civ-heat-stable-pushed" in html
    assert "civ-heat-exploring-skipped" in html
    assert html.count("civ-heat-cell") == 2

