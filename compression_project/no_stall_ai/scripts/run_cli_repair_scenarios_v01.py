from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any


def run_missing_pytest_scenarios(count: int, out_json: Path, *, dry_run: bool = False) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    repo_root = Path.cwd()
    for index in range(1, count + 1):
        with TemporaryDirectory(prefix=f"nostall_repair_{index}_") as tmp:
            workdir = Path(tmp)
            (workdir / "pyproject.toml").write_text("[project]\nname='tmp'\n", encoding="utf-8")
            subprocess.run([sys.executable, "-m", "venv", ".venv"], cwd=workdir, check=True)
            command = [
                sys.executable,
                "-m",
                "no_stall.nl_cli.repair_cli_v01",
                "repair",
                "missing_pytest",
                "--cwd",
                str(workdir),
                "--json",
            ]
            if dry_run:
                command.append("--dry-run")

            completed = subprocess.run(
                command,
                cwd=repo_root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
                timeout=180,
            )
            try:
                payload = json.loads(completed.stdout)
            except json.JSONDecodeError:
                payload = {
                    "success": False,
                    "score": 0.0,
                    "confidence": 0.0,
                    "stdout": completed.stdout,
                    "stderr": completed.stderr,
                }
            rows.append(
                {
                    "index": index,
                    "dry_run": dry_run,
                    "returncode": completed.returncode,
                    "success": bool(payload.get("success")),
                    "score": float(payload.get("score", 0.0)),
                    "confidence": float(payload.get("confidence", 0.0)),
                    "strategy_name": payload.get("strategy_name", ""),
                    "error": payload.get("error", ""),
                    "decision_log": payload.get("decision_log", {}),
                    "stdout_tail": completed.stdout[-1000:],
                    "stderr_tail": completed.stderr[-1000:],
                }
            )
            status = "SUCCESS" if rows[-1]["success"] else "FAILED"
            print(f"Run {index}: missing_pytest")
            print(f"  Strategy: {rows[-1]['strategy_name']}")
            print(f"  Score: {rows[-1]['score']:.3f}")
            print(f"  Confidence: {rows[-1]['confidence']:.3f}")
            print(f"  Status: {status}")

    success_count = sum(1 for row in rows if row["success"])
    result = {
        "scenario": "missing_pytest",
        "dry_run": dry_run,
        "count": count,
        "success_count": success_count,
        "success_rate": success_count / count if count else 0.0,
        "avg_score": sum(row["score"] for row in rows) / count if count else 0.0,
        "avg_confidence": sum(row["confidence"] for row in rows) / count if count else 0.0,
        "rows": rows,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run NoStall CLI repair scenarios.")
    parser.add_argument("--count", type=int, default=3)
    parser.add_argument("--out-json", default="logs/cli_repair/missing_pytest_scenarios.json")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    result = run_missing_pytest_scenarios(args.count, Path(args.out_json), dry_run=args.dry_run)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["success_count"] == args.count else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
