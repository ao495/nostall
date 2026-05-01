from __future__ import annotations

from pathlib import Path
from typing import Any

from no_stall_ai.no_stall.minis.auto_heal_mini.heal_core import AutoHealEngine


def test_auto_heal_engine_missing_pytest_direct_install(monkeypatch, tmp_path: Path) -> None:
    (tmp_path / ".venv" / "Scripts").mkdir(parents=True)
    (tmp_path / ".venv" / "Lib").mkdir()
    (tmp_path / ".venv" / "Scripts" / "python.exe").write_text("", encoding="utf-8")

    calls: list[list[str]] = []

    def fake_run_command(self, command: Any, context: dict[str, Any], *, timeout: int = 30):
        tokens = command if isinstance(command, list) else str(command).split()
        calls.append([str(token) for token in tokens])
        if tokens[:4] == ["python", "-m", "pip", "list"]:
            return {"success": True, "stdout": "", "stderr": "", "returncode": 0}
        if tokens[:3] == ["git", "status", "--porcelain"]:
            return {"success": True, "stdout": "", "stderr": "", "returncode": 0}
        return {"success": True, "stdout": "ok", "stderr": "", "returncode": 0}

    monkeypatch.setattr(AutoHealEngine, "run_command", fake_run_command)

    result = AutoHealEngine().repair(
        "missing_pytest",
        "No module named pytest",
        cwd=tmp_path,
    )

    assert result["success"] is True
    assert result["strategy_name"] == "direct_install_strategy"
    assert result["score"] == 1.0
    assert result["confidence"] == 1.0
    assert ["python", "-m", "pip", "install", "pytest"] in calls
    decision_log = result["decision_log"]
    assert decision_log["decision"]["selected_strategy"] == "direct_install_strategy"
    assert decision_log["context_snapshot"]["venv_exists"] is True
    assert decision_log["context_snapshot"]["venv_broken_likely"] is False
    rejected = {
        row["strategy"]: row
        for row in decision_log["decision"]["alternatives_available"]
    }
    assert rejected["env_rebuild_strategy"]["precondition_met"] is False
    assert rejected["env_rebuild_strategy"]["reason_rejected"]["venv_broken_likely"] == {
        "required": True,
        "actual": False,
    }
    assert decision_log["judgment"]["decision_correct"] is True


def test_auto_heal_engine_path_error_uses_existing_assist(monkeypatch, tmp_path: Path) -> None:
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_preflight_check_v01.py").write_text(
        "def test_ok():\n    assert True\n",
        encoding="utf-8",
    )

    def fake_run_command(self, command: Any, context: dict[str, Any], *, timeout: int = 30):
        tokens = command if isinstance(command, list) else str(command).split()
        if tokens[:4] == ["python", "-m", "pip", "list"]:
            return {"success": True, "stdout": "", "stderr": "", "returncode": 0}
        if tokens[:3] == ["git", "status", "--porcelain"]:
            return {"success": True, "stdout": "", "stderr": "", "returncode": 0}
        return {"success": True, "stdout": "ok", "stderr": "", "returncode": 0}

    monkeypatch.setattr(AutoHealEngine, "run_command", fake_run_command)

    result = AutoHealEngine().repair(
        "path_error",
        "file or directory not found",
        cwd=tmp_path,
        command=["python", "-m", "pytest", "tests/test_preflight.py", "-q"],
    )

    assert result["success"] is True
    assert result["strategy_name"] == "find_similar_tests_strategy"
    assert result["steps"][0]["data"]["recommended_path"] == r"tests\test_preflight_check_v01.py"
    assert "safe_rerun_command" in result["steps"][0]["data"]
    assert result["decision_log"]["decision"]["selected_strategy"] == "find_similar_tests_strategy"


def test_auto_heal_engine_broken_venv_selects_env_rebuild(monkeypatch, tmp_path: Path) -> None:
    (tmp_path / "requirements.txt").write_text("pytest\n", encoding="utf-8")
    (tmp_path / ".venv").mkdir()

    def fake_run_command(self, command: Any, context: dict[str, Any], *, timeout: int = 30):
        tokens = command if isinstance(command, list) else str(command).split()
        if tokens[:4] == ["python", "-m", "pip", "list"]:
            return {"success": True, "stdout": "", "stderr": "", "returncode": 0}
        if tokens[:3] == ["git", "status", "--porcelain"]:
            return {"success": True, "stdout": "", "stderr": "", "returncode": 0}
        return {"success": True, "stdout": "ok", "stderr": "", "returncode": 0}

    monkeypatch.setattr(AutoHealEngine, "run_command", fake_run_command)

    result = AutoHealEngine().repair_with_decision_log(
        "missing_pytest",
        "No module named pytest",
        cwd=tmp_path,
        dry_run=True,
    )

    assert result["strategy_name"] == "env_rebuild_strategy"
    decision_log = result["decision_log"]
    assert decision_log["context_snapshot"]["venv_broken_likely"] is True
    assert decision_log["decision"]["selected_strategy"] == "env_rebuild_strategy"
    rejected = {
        row["strategy"]: row
        for row in decision_log["decision"]["alternatives_available"]
    }
    assert rejected["direct_install_strategy"]["reason_rejected"]["venv_broken_likely"] == {
        "required": False,
        "actual": True,
    }
