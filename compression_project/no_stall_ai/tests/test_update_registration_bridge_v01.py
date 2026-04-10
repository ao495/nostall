from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from no_stall.update_manager_v01 import UpdateManagerV01
from no_stall.update_registration_bridge_v01 import (
    build_update_metadata_from_git_diff,
    register_update_from_git_diff,
)


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )


def _init_repo(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init")


def test_build_metadata_from_changed_files() -> None:
    metadata = build_update_metadata_from_git_diff(
        changed_files=["no_stall/update_manager_v01.py", "tests/test_update_manager_v01.py"],
        layer="policy",
        diff_range="working_tree",
    )

    assert metadata["layer"] == "policy"
    assert metadata["source"] == "git_diff"
    assert metadata["changed_files"] == ["no_stall/update_manager_v01.py", "tests/test_update_manager_v01.py"]
    assert metadata["diff_range"] == "working_tree"
    assert metadata["update_id"].startswith("policy:")


def test_register_update_from_git_diff_registers_to_manager(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _init_repo(repo)
    (repo / "src").mkdir(parents=True, exist_ok=True)
    changed_file = repo / "src" / "a.py"
    changed_file.write_text("print('v1')\n", encoding="utf-8")

    manager = UpdateManagerV01(tmp_path / "update_registry_v01.json")
    result = register_update_from_git_diff(
        manager=manager,
        repo_path=repo,
        layer="policy",
        artifact_path="configs/operational_policy_v02.json",
        candidate_version="v02",
        base_version="v01",
        include_paths=["src"],
        allowed_prefixes=["src"],
    )

    assert result["changed_files"] == ["src/a.py"]
    update_id = result["metadata"]["update_id"]
    row = manager.get_update(update_id)
    assert row is not None
    assert row["metadata"]["source"] == "git_diff"
    assert row["metadata"]["changed_files"] == ["src/a.py"]


def test_register_update_from_git_diff_rejects_when_no_changes(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _init_repo(repo)
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "a.py").write_text("print('stable')\n", encoding="utf-8")
    _git(repo, "add", "src/a.py")
    _git(repo, "checkout", "--", "src/a.py")

    manager = UpdateManagerV01(tmp_path / "update_registry_v01.json")
    with pytest.raises(ValueError, match="no changed files"):
        register_update_from_git_diff(
            manager=manager,
            repo_path=repo,
            layer="policy",
            artifact_path="configs/operational_policy_v03.json",
            candidate_version="v03",
            base_version="v02",
            include_paths=["src"],
            allowed_prefixes=["src"],
        )


def test_register_update_from_git_diff_strict_scope_rejects_out_of_scope(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _init_repo(repo)
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "docs").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "a.py").write_text("print('x')\n", encoding="utf-8")
    (repo / "docs" / "note.md").write_text("# note\n", encoding="utf-8")

    manager = UpdateManagerV01(tmp_path / "update_registry_v01.json")
    with pytest.raises(ValueError, match="out-of-scope"):
        register_update_from_git_diff(
            manager=manager,
            repo_path=repo,
            layer="policy",
            artifact_path="configs/operational_policy_v04.json",
            candidate_version="v04",
            base_version="v03",
            include_paths=["src", "docs"],
            allowed_prefixes=["src"],
            strict_scope=True,
        )


def test_generated_update_id_differs_for_different_changed_files() -> None:
    m1 = build_update_metadata_from_git_diff(
        changed_files=["src/a.py"],
        layer="policy",
        created_at="2026-04-10T00:00:00+00:00",
    )
    m2 = build_update_metadata_from_git_diff(
        changed_files=["src/b.py"],
        layer="policy",
        created_at="2026-04-10T00:00:00+00:00",
    )
    assert m1["update_id"] != m2["update_id"]
