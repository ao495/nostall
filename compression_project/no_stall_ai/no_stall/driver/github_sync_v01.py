from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List


def _run_git(args: Iterable[str], cwd: Path) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


class GitHubSyncV01:
    """Sync latest snapshot directory to a Git repository."""

    def __init__(
        self,
        *,
        snapshot_store_dir: str = "no_stall/snapshots",
        history_jsonl_path: str = "no_stall/github/state/github_sync_history.jsonl",
        repo_url: str | None = None,
        branch: str | None = None,
        local_repo_dir: str | None = None,
    ) -> None:
        self.snapshot_store_dir = Path(snapshot_store_dir)
        self.history_jsonl_path = Path(history_jsonl_path)
        self.repo_url = repo_url or os.getenv("GITHUB_SNAPSHOT_REPO", "").strip()
        self.branch = branch or os.getenv("GITHUB_SNAPSHOT_BRANCH", "main").strip() or "main"
        self.local_repo_dir = Path(
            local_repo_dir
            or os.getenv("GITHUB_SNAPSHOT_LOCAL_DIR", "no_stall/github_repo_cache/snapshots_repo").strip()
            or "no_stall/github_repo_cache/snapshots_repo"
        )

    def push_latest(self, *, dry_run: bool = False) -> Dict[str, Any]:
        latest = self._find_latest_snapshot()
        if latest is None:
            result = {
                "status": "skipped",
                "reason": "no_snapshot",
                "commit_message": "(skipped)",
                "pushed": False,
            }
            self._append_history(result)
            return result
        return self.push_snapshot(latest, dry_run=dry_run)

    def push_snapshot(self, snapshot_dir: str | Path, *, dry_run: bool = False) -> Dict[str, Any]:
        src = Path(snapshot_dir)
        if not src.exists() or not src.is_dir():
            raise FileNotFoundError(f"snapshot directory not found: {src}")
        if not self.repo_url:
            result = {
                "status": "skipped",
                "reason": "missing_repo_url",
                "snapshot_dir": str(src),
                "commit_message": "(skipped)",
                "pushed": False,
            }
            self._append_history(result)
            return result

        self._init_repo_if_needed(dry_run=dry_run)
        assert self.local_repo_dir.exists()
        target = self.local_repo_dir / src.name
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(src, target)

        metadata = self._load_metadata(src)
        commit_message = self._build_commit_message(src.name, metadata)
        if dry_run:
            result = {
                "status": "dry_run",
                "snapshot_dir": str(src),
                "repo_dir": str(self.local_repo_dir),
                "target_dir": str(target),
                "commit_message": commit_message,
                "pushed": False,
            }
            self._append_history(result)
            return result

        _run_git(["add", "--all"], self.local_repo_dir)
        staged = _run_git(["status", "--porcelain"], self.local_repo_dir)
        if not staged.strip():
            result = {
                "status": "no_changes",
                "snapshot_dir": str(src),
                "repo_dir": str(self.local_repo_dir),
                "commit": "",
                "commit_message": "(no commit)",
                "pushed": False,
            }
            self._append_history(result)
            return result

        _run_git(["commit", "-m", commit_message], self.local_repo_dir)
        _run_git(["push", "origin", self.branch], self.local_repo_dir)
        commit_hash = _run_git(["rev-parse", "HEAD"], self.local_repo_dir)
        result = {
            "status": "pushed",
            "snapshot_dir": str(src),
            "repo_dir": str(self.local_repo_dir),
            "commit": commit_hash,
            "commit_message": commit_message,
            "pushed": True,
        }
        self._append_history(result)
        return result

    def _find_latest_snapshot(self) -> Path | None:
        if not self.snapshot_store_dir.exists():
            return None
        dirs = [p for p in self.snapshot_store_dir.iterdir() if p.is_dir()]
        if not dirs:
            return None

        def _latest_mtime(path: Path) -> float:
            try:
                latest = path.stat().st_mtime
            except Exception:
                latest = 0.0
            # Consider all children; some tests update files inside the snapshot dir
            # (e.g. writing a marker). Use the newest modification time among them.
            try:
                for child in path.rglob("*"):
                    try:
                        cmt = child.stat().st_mtime
                        if cmt > latest:
                            latest = cmt
                    except Exception:
                        continue
            except Exception:
                pass
            return latest

        return max(dirs, key=_latest_mtime)

    def _init_repo_if_needed(self, *, dry_run: bool = False) -> None:
        git_dir = self.local_repo_dir / ".git"
        if git_dir.exists():
            if not dry_run:
                _run_git(["fetch", "origin"], self.local_repo_dir)
                _run_git(["checkout", self.branch], self.local_repo_dir)
                _run_git(["pull", "--rebase", "origin", self.branch], self.local_repo_dir)
            return

        self.local_repo_dir.parent.mkdir(parents=True, exist_ok=True)
        if dry_run:
            self.local_repo_dir.mkdir(parents=True, exist_ok=True)
            return
        subprocess.run(
            ["git", "clone", "--branch", self.branch, self.repo_url, str(self.local_repo_dir)],
            check=True,
            capture_output=True,
            text=True,
        )

    @staticmethod
    def _load_metadata(snapshot_dir: Path) -> Dict[str, Any]:
        meta = snapshot_dir / "metadata.json"
        if not meta.exists():
            return {}
        try:
            return json.loads(meta.read_text(encoding="utf-8"))
        except Exception:
            return {}

    @staticmethod
    def _build_commit_message(snapshot_id: str, metadata: Dict[str, Any]) -> str:
        phase = str(metadata.get("phase", "unknown"))
        eq = metadata.get("equilibrium_score")
        if isinstance(eq, (int, float)):
            return f"snapshot: {snapshot_id} (phase={phase}, eq={eq:.3f})"
        return f"snapshot: {snapshot_id} (phase={phase})"

    def _append_history(self, result: Dict[str, Any]) -> None:
        row = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": str(result.get("status", "unknown")),
            "commit_hash": str(result.get("commit", ""))[:7],
            "snapshot_id": Path(str(result.get("snapshot_dir", ""))).name
            if str(result.get("snapshot_dir", "")).strip()
            else "",
            "commit_message": str(result.get("commit_message", "")),
        }
        self.history_jsonl_path.parent.mkdir(parents=True, exist_ok=True)
        with self.history_jsonl_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def push_latest_snapshot(
    *,
    snapshot_store_dir: str = "no_stall/snapshots",
    history_jsonl_path: str = "no_stall/github/state/github_sync_history.jsonl",
    repo_url: str | None = None,
    branch: str | None = None,
    local_repo_dir: str | None = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    sync = GitHubSyncV01(
        snapshot_store_dir=snapshot_store_dir,
        history_jsonl_path=history_jsonl_path,
        repo_url=repo_url,
        branch=branch,
        local_repo_dir=local_repo_dir,
    )
    return sync.push_latest(dry_run=dry_run)


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync NoStall snapshots to GitHub repository.")
    parser.add_argument("command", choices=["push-latest"], help="Command to execute.")
    parser.add_argument("--snapshot-store-dir", default="no_stall/snapshots")
    parser.add_argument("--history-jsonl-path", default="no_stall/github/state/github_sync_history.jsonl")
    parser.add_argument("--repo-url", default=None)
    parser.add_argument("--branch", default=None)
    parser.add_argument("--local-repo-dir", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--silent", action="store_true")
    parser.add_argument("--result-json", default=None, help="Optional path to write sync result JSON.")
    args = parser.parse_args()

    if args.command == "push-latest":
        result = push_latest_snapshot(
            snapshot_store_dir=args.snapshot_store_dir,
            history_jsonl_path=args.history_jsonl_path,
            repo_url=args.repo_url,
            branch=args.branch,
            local_repo_dir=args.local_repo_dir,
            dry_run=args.dry_run,
        )
    else:
        raise ValueError(f"unknown command: {args.command}")

    if args.result_json:
        out = Path(args.result_json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    if not args.silent:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"github_sync_status={result.get('status', 'unknown')}")
        print(f"github_sync_pushed={str(bool(result.get('pushed', False))).lower()}")
        if result.get("commit"):
            print(f"github_sync_commit={result['commit']}")
        if result.get("reason"):
            print(f"github_sync_reason={result['reason']}")


if __name__ == "__main__":
    main()
