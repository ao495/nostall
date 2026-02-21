import argparse
import csv
import json
from pathlib import Path
from uuid import uuid4

from ema_utils import apply_ema
from mini_core.orchestrator_interface import handle_goal_request
from mini_core.xp_stats_fade import faded_xp_stats
from mini_os_cli import cli_action
from mini_sleep import filter_awake, post_run


def load_goals(path: Path):
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if not row.get("goal"):
                    continue
                yield {
                    "goal": row["goal"],
                    "deadline": int(row["deadline"]) if row.get("deadline") else None,
                    "priority": row.get("priority"),
                    "category": row.get("category"),
                    "success_threshold": float(row["threshold"]) if row.get("threshold") else None,
                }
    else:
        with path.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                record = json.loads(line)
                yield {
                    "goal": record["goal"],
                    "deadline": record.get("deadline"),
                    "priority": record.get("priority"),
                    "category": record.get("category"),
                    "success_threshold": record.get("threshold"),
                }


def run_goal(entry, default_threshold):
    goal_request = {
        "goal_id": str(uuid4()),
        "description": entry["goal"],
        "success_threshold": entry["success_threshold"] or default_threshold,
        "context": {},
    }
    if entry["deadline"] is not None:
        goal_request["context"]["deadline_sec"] = entry["deadline"]

    result = handle_goal_request(goal_request)
    action = cli_action(result)
    stats = faded_xp_stats()
    ema_avg = apply_ema(stats["avg"], alpha=0.3)
    preferred = filter_awake(sorted(ema_avg, key=ema_avg.get, reverse=True))[:3]

    print(
        f"goal='{entry['goal']}' action={action} status={result.status} "
        f"deadline={entry.get('deadline') or 'default'} preferred={preferred}"
    )
    post_run(result.top_contributors, ema_avg, result.timed_out)
    return result


def parse_args():
    parser = argparse.ArgumentParser(description="Feed structured goals through MINI OS")
    parser.add_argument("path", type=Path, help="path to CSV or JSONL goals file")
    parser.add_argument(
        "--threshold", type=float, default=0.7, help="default success threshold"
    )
    return parser.parse_args()


def main():
    args = parse_args()
    if not args.path.exists():
        raise SystemExit(f"{args.path} not found")

    for entry in load_goals(args.path):
        run_goal(entry, args.threshold)


if __name__ == "__main__":
    main()
