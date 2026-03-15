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


def _load_manifest(path: Path) -> List[Dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError("scenario-manifest-json は JSON 配列である必要があります。")
    rows: List[Dict[str, Any]] = []
    for raw in payload:
        if not isinstance(raw, dict):
            continue
        rows.append(dict(raw))
    if not rows:
        raise ValueError("scenario が 1 件もありません。")
    return rows


def _normalize_url(url: str) -> str:
    raw = str(url).strip()
    if raw.startswith(("http://", "https://", "file://")):
        return raw
    p = Path(raw)
    if not p.is_absolute():
        p = ROOT / p
    return p.resolve().as_uri()


def _run_once(
    *,
    url: str,
    goal: str,
    output_dir: Path,
    ui_map_mini_dir: Path,
    headless: bool,
    action_mini: bool,
    max_steps: int,
    max_retries: int,
    scenario_name: str,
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
    if action_mini:
        cmd.append("--action-mini")
    else:
        cmd.append("--no-action-mini")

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
        "scenario": scenario_name,
        "url": url,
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
    by_scenario: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        goal = str(row.get("goal", ""))
        scenario = str(row.get("scenario", ""))
        for key, bucket in ((goal, by_goal), (scenario, by_scenario)):
            item = bucket.setdefault(key, {"runs": 0, "success": 0, "statuses": {}})
            item["runs"] += 1
            if row.get("status") == "success":
                item["success"] += 1
            status = str(row.get("status", "")) or f"returncode_{row.get('returncode', 0)}"
            item["statuses"][status] = int(item["statuses"].get(status, 0)) + 1

    for bucket in (by_goal, by_scenario):
        for _, item in bucket.items():
            item["success_rate"] = (item["success"] / item["runs"]) if item["runs"] else 0.0

    return {
        "total_runs": len(rows),
        "success_runs": len(success_rows),
        "success_rate": (len(success_rows) / len(rows)) if rows else 0.0,
        "by_goal": by_goal,
        "by_scenario": by_scenario,
    }


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run mixed UI plan batch for UI-Map Mini correlation sampling")
    p.add_argument(
        "--scenario-manifest-json",
        required=True,
        help="Scenario manifest (.json array). Each row: {name,url,repeat,goal/goals}",
    )
    p.add_argument(
        "--goals-json",
        default="",
        help="Fallback goal list (.json array or .txt one goal per line)",
    )
    p.add_argument("--default-repeat", type=int, default=3, help="Fallback repeat count per scenario")
    p.add_argument("--output-dir", required=True, help="Directory for per-run output json")
    p.add_argument("--ui-map-mini-dir", required=True, help="Directory for UI-Map Mini cache/logs")
    p.add_argument("--headless", action="store_true", help="Run browser headless")
    p.add_argument(
        "--action-mini",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable Action Mini during batch execution",
    )
    p.add_argument("--max-steps", type=int, default=8, help="Max planning steps")
    p.add_argument("--max-retries", type=int, default=2, help="Max retries per step")
    return p.parse_args()


def main() -> int:
    args = _parse_args()
    scenarios = _load_manifest(Path(args.scenario_manifest_json))
    fallback_goals = _load_goals(Path(args.goals_json)) if str(args.goals_json).strip() else []
    output_dir = Path(args.output_dir)
    ui_map_mini_dir = Path(args.ui_map_mini_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    ui_map_mini_dir.mkdir(parents=True, exist_ok=True)

    planned_runs = 0
    scenario_plans: List[Dict[str, Any]] = []
    for scenario in scenarios:
        repeat = max(1, int(scenario.get("repeat", args.default_repeat)))
        if isinstance(scenario.get("goals"), list):
            goals = [str(x).strip() for x in scenario.get("goals", []) if str(x).strip()]
        elif str(scenario.get("goal", "")).strip():
            goals = [str(scenario.get("goal", "")).strip()]
        else:
            goals = list(fallback_goals)
        if not goals:
            raise ValueError(f"scenario={scenario.get('name', '')} に goal がありません。")
        planned_runs += len(goals) * repeat
        scenario_plans.append(
            {
                "name": str(scenario.get("name", "")) or f"scenario_{len(scenario_plans):03d}",
                "url": _normalize_url(str(scenario.get("url", ""))),
                "repeat": repeat,
                "goals": goals,
            }
        )

    rows: List[Dict[str, Any]] = []
    current = 0
    for scenario in scenario_plans:
        for goal in scenario["goals"]:
            for _ in range(int(scenario["repeat"])):
                current += 1
                print(f"[batch-v02] {current}/{planned_runs} scenario={scenario['name']} goal={goal}")
                row = _run_once(
                    url=scenario["url"],
                    goal=goal,
                    output_dir=output_dir,
                    ui_map_mini_dir=ui_map_mini_dir,
                    headless=bool(args.headless),
                    action_mini=bool(args.action_mini),
                    max_steps=max(1, int(args.max_steps)),
                    max_retries=max(0, int(args.max_retries)),
                    scenario_name=scenario["name"],
                )
                rows.append(row)
                print(
                    f"[batch-v02] status={row['status']} step_count={row['step_count']} "
                    f"last_success_mode={row['last_success_mode']} returncode={row['returncode']}"
                )

    summary = _summarize(rows)
    summary["scenario_manifest_json"] = str(Path(args.scenario_manifest_json))
    summary["scenario_plans"] = scenario_plans
    summary["runs"] = rows

    summary_path = output_dir / "ui_plan_batch_summary_v02.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"batch_summary_json={summary_path}")
    print(f"total_runs={summary['total_runs']}")
    print(f"success_rate={summary['success_rate']:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
