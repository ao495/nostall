from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.parallel_decision import SnapshotFactoryV01, SnapshotSandboxDryRunV01


def test_snapshot_generation_v01(tmp_path: Path) -> None:
    factory = SnapshotFactoryV01(str(tmp_path / "snapshots_v01"))
    snapshots = factory.generate_all(parent_state="main")

    assert set(snapshots.keys()) == {"design", "implement", "test"}

    for snapshot_type, snap in snapshots.items():
        snapshot_path = Path(snap["path"])
        metadata_path = snapshot_path / "metadata.json"
        sandbox_dir = snapshot_path / "sandbox"

        assert snapshot_path.exists(), snapshot_type
        assert sandbox_dir.exists(), snapshot_type
        assert metadata_path.exists(), snapshot_type

        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        for key in (
            "snapshot_id",
            "type",
            "parent",
            "timestamp",
            "sandbox_path",
            "scope",
            "version",
        ):
            assert key in metadata

        assert metadata["type"] == snapshot_type
        assert metadata["parent"] == "main"
        assert Path(metadata["sandbox_path"]).resolve() == sandbox_dir.resolve()

        scope = metadata.get("scope", {})
        assert isinstance(scope, dict)
        assert isinstance(scope.get("read_only", []), list)
        assert isinstance(scope.get("write_only", []), list)
        assert str(sandbox_dir) in scope.get("write_only", [])


def test_snapshot_sandbox_dry_run_v01(tmp_path: Path) -> None:
    factory = SnapshotFactoryV01(str(tmp_path / "snapshots_v01"))
    snapshots = factory.generate_all(parent_state="nostall_main")
    one = snapshots["design"]
    metadata_path = Path(one["path"]) / "metadata.json"

    result = SnapshotSandboxDryRunV01().check(str(metadata_path))
    assert result["snapshot_id"] == one["metadata"]["snapshot_id"]
    assert result["safe"] is True
    assert isinstance(result["allowed_write"], list)
    assert isinstance(result["forbidden_write"], list)
    assert any("sandbox" in p for p in result["allowed_write"])
    assert "no_stall" in result["forbidden_write"]

