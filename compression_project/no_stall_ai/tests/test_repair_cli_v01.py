from __future__ import annotations

from typing import Any

from no_stall_ai.no_stall.nl_cli import repair_cli_v01


def test_repair_cli_v01_dry_run_json(monkeypatch, tmp_path, capsys) -> None:
    def fake_run_command(self, command: Any, context: dict[str, Any], *, timeout: int = 30):
        tokens = command if isinstance(command, list) else str(command).split()
        if tokens[:4] == ["python", "-m", "pip", "list"]:
            return {"success": True, "stdout": "", "stderr": "", "returncode": 0}
        if tokens[:3] == ["git", "status", "--porcelain"]:
            return {"success": True, "stdout": "", "stderr": "", "returncode": 0}
        return {"success": True, "stdout": "ok", "stderr": "", "returncode": 0}

    monkeypatch.setattr(repair_cli_v01.AutoHealEngine, "run_command", fake_run_command)
    exit_code = repair_cli_v01.main(
        [
            "repair",
            "missing_pytest",
            "--cwd",
            str(tmp_path),
            "--dry-run",
            "--json",
        ]
    )
    captured = capsys.readouterr()

    assert exit_code == 0
    assert '"strategy_name": "direct_install_strategy"' in captured.out
    assert '"success": true' in captured.out


def test_repair_cli_v01_visual_output_and_markdown_log(monkeypatch, tmp_path, capsys) -> None:
    def fake_run_command(self, command: Any, context: dict[str, Any], *, timeout: int = 30):
        tokens = command if isinstance(command, list) else str(command).split()
        if tokens[:4] == ["python", "-m", "pip", "list"]:
            return {"success": True, "stdout": "", "stderr": "", "returncode": 0}
        if tokens[:3] == ["git", "status", "--porcelain"]:
            return {"success": True, "stdout": "", "stderr": "", "returncode": 0}
        return {"success": True, "stdout": "ok", "stderr": "", "returncode": 0}

    log_dir = tmp_path / "repair_logs"
    monkeypatch.setattr(repair_cli_v01.AutoHealEngine, "run_command", fake_run_command)
    exit_code = repair_cli_v01.main(
        [
            "repair",
            "missing_pytest",
            "--cwd",
            str(tmp_path),
            "--dry-run",
            "--log-dir",
            str(log_dir),
        ]
    )
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "Analyzing error" in captured.out
    assert "Strategy selection" in captured.out
    assert "Recovery successful" in captured.out
    assert "Full log:" in captured.out
    reports = list(log_dir.glob("repair_missing_pytest_*.md"))
    assert len(reports) == 1
    report_text = reports[0].read_text(encoding="utf-8")
    assert "# NoStall Repair Log" in report_text
    assert "**Selected**: direct_install_strategy" in report_text
