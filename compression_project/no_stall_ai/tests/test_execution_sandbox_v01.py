from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.sandbox import ExecutionSandboxV01


def test_execution_sandbox_v01_commit_promotes_files(tmp_path: Path) -> None:
    target = tmp_path / "target"
    source_rel = Path("output")

    with ExecutionSandboxV01(runtime_root=str(tmp_path / "sandbox"), cleanup_on_exit=False) as sb:
        src = sb.work_dir / source_rel
        src.mkdir(parents=True, exist_ok=True)
        (src / "a.txt").write_text("ok", encoding="utf-8")
        sb.promote_tree(src, target)

    assert (target / "a.txt").exists()
    assert (target / "a.txt").read_text(encoding="utf-8") == "ok"


def test_execution_sandbox_v01_rollback_on_exception(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.mkdir(parents=True, exist_ok=True)
    before = target / "keep.txt"
    before.write_text("keep", encoding="utf-8")

    try:
        with ExecutionSandboxV01(runtime_root=str(tmp_path / "sandbox"), cleanup_on_exit=True) as sb:
            src = sb.work_dir / "output"
            src.mkdir(parents=True, exist_ok=True)
            (src / "new.txt").write_text("new", encoding="utf-8")
            raise RuntimeError("fail before promote")
    except RuntimeError:
        pass

    assert before.exists()
    assert before.read_text(encoding="utf-8") == "keep"
    assert not (target / "new.txt").exists()

