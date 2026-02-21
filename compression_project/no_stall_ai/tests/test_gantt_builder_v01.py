from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.parallel_decision import GanttBuilderV01, SnapshotFactoryV01


def test_gantt_builder_v01(tmp_path: Path) -> None:
    factory = SnapshotFactoryV01(str(tmp_path / "snapshots"))
    snapshots = factory.generate_all(parent_state="main")

    builder = GanttBuilderV01(str(tmp_path / "output"))
    gantt_path = Path(builder.build(snapshots))
    assert gantt_path.exists()

    rows = json.loads(gantt_path.read_text(encoding="utf-8"))
    assert isinstance(rows, list)
    assert len(rows) == 3

    assert rows[0]["type"] == "design"
    assert rows[1]["type"] == "implement"
    assert rows[2]["type"] == "test"

    assert rows[0]["depends_on"] is None
    assert rows[1]["depends_on"] == "design"
    assert rows[2]["depends_on"] == "implement"

    for row in rows:
        assert row.get("snapshot_id")
        assert row.get("sandbox")
        assert int(row.get("duration_estimate", 0)) >= 1

