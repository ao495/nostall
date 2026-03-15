from __future__ import annotations

import argparse
import json
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List


ROOT = Path(__file__).resolve().parents[1]


def _load_goals(path: Path) -> List[str]:
    if path.suffix.lower() == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, list):
            raise ValueError("goals-json は JSON 配列である必要があります。")
        goals = [str(x).strip() for x in payload if str(x).strip()]
    else:
        goals = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not goals:
        raise ValueError("goal が 1 件もありません。")
    return goals


def _run_once(
    *,
    url: str,
    goal: str,
    output_dir: Path,
    ui_map_mini_dir: Path,
    headless: bool,
    max_steps: int,
    max_retries: int,
) -> Dict[str, Any]:
    run_id = uuid.uuid4().hex
    out_json = output_dir / f"{run_id}.json"
    cmd = [
        sys.executable,
        "scripts/run_ui_plan_v21_playwright.py",
        "--url",
        url,
        "--goal",
        goal,
        "--output-json",
        str(out_json),
        "--ui-map-mini-dir",
        str(ui_map_mini_dir),
        "--max-steps",
        str(max_steps),
        "--max-retries",
        str(max_retries),
    ]
    if headless:
        cmd.append("--headless")

    completed = subprocess.run(
        cmd,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )

    result_payload: Dict[str, Any] = {}
    if out_json.exists():
        try:
            result_payload = json.loads(out_json.read_text(encoding="utf-8"))
        except Exception:
            result_payload = {}

    plan_state = result_payload.get("plan_state", {}) if isinstance(result_payload, dict) else {}
    return {
        "run_id": run_id,
        "goal": goal,
        "output_json": str(out_json),
        "returncode": int(completed.returncode),
        "status": str(plan_state.get("status", "")),
        "step_count": int(plan_state.get("step_count", 0)) if isinstance(plan_state, dict) else 0,
        "last_success_mode": str(plan_state.get("last_success_mode", "")) if isinstance(plan_state, dict) else "",
        "stdout_tail": "\n".join((completed.stdout or "").strip().splitlines()[-5:]),
        "stderr_tail": "\n".join((completed.stderr or "").strip().splitlines()[-5:]),
    }


def _summarize(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    success_rows = [r for r in rows if r.get("status") == "success"]
    by_goal: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        goal = str(row.get("goal", ""))
        item = by_goal.setdefault(goal, {"runs": 0, "success": 0, "statuses": {}})
        item["runs"] += 1
        if row.get("status") == "success":
            item["success"] += 1
        status = str(row.get("status", "")) or f"returncode_{row.get('returncode', 0)}"
        item["statuses"][status] = int(item["statuses"].get(status, 0)) + 1

    for goal, item in by_goal.items():
        item["success_rate"] = (item["success"] / item["runs"]) if item["runs"] else 0.0

    return {
        "total_runs": len(rows),
        "success_runs": len(success_rows),
        "success_rate": (len(success_rows) / len(rows)) if rows else 0.0,
        "by_goal": by_goal,
    }


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run UI plan batch for UI-Map Mini correlation sampling")
    p.add_argument("--url", required=True, help="Target URL")
    p.add_argument(
        "--goals-json",
        required=True,
        help="Goal list path (.json array or .txt one goal per line)",
    )
    p.add_argument("--repeat", type=int, default=3, help="Repeat count per goal")
    p.add_argument("--output-dir", required=True, help="Directory for per-run output json")
    p.add_argument("--ui-map-mini-dir", required=True, help="Directory for UI-Map Mini cache/logs")
    p.add_argument("--headless", action="store_true", help="Run browser headless")
    p.add_argument("--max-steps", type=int, default=8, help="Max planning steps")
    p.add_argument("--max-retries", type=int, default=2, help="Max retries per step")
    return p.parse_args()


def main() -> int:
    args = _parse_args()
    goals = _load_goals(Path(args.goals_json))
    output_dir = Path(args.output_dir)
    ui_map_mini_dir = Path(args.ui_map_mini_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    ui_map_mini_dir.mkdir(parents=True, exist_ok=True)

    rows: List[Dict[str, Any]] = []
    total = len(goals) * max(1, int(args.repeat))
    current = 0
    for goal in goals:
        for _ in range(max(1, int(args.repeat))):
            current += 1
            print(f"[batch] {current}/{total} goal={goal}")
            row = _run_once(
                url=args.url,
                goal=goal,
                output_dir=output_dir,
                ui_map_mini_dir=ui_map_mini_dir,
                headless=bool(args.headless),
                max_steps=max(1, int(args.max_steps)),
                max_retries=max(0, int(args.max_retries)),
            )
            rows.append(row)
            print(
                f"[batch] status={row['status']} step_count={row['step_count']} "
                f"last_success_mode={row['last_success_mode']} returncode={row['returncode']}"
            )

    summary = _summarize(rows)
    summary["url"] = args.url
    summary["goals"] = goals
    summary["repeat"] = int(args.repeat)
    summary["runs"] = rows

    summary_path = output_dir / "ui_plan_batch_summary_v01.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"batch_summary_json={summary_path}")
    print(f"total_runs={summary['total_runs']}")
    print(f"success_rate={summary['success_rate']:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
