import argparse
import json

from ema_utils import apply_ema
from mini_core.orchestrator_interface import handle_goal_request
from mini_core.xp_stats_fade import faded_xp_stats
from mini_sleep import awake_minis, filter_awake, post_run


def parse_args():
    parser = argparse.ArgumentParser(prog="mini-os", description="MINI OS CLI adapter")
    sub = parser.add_subparsers(dest="cmd", required=True)

    run = sub.add_parser("run", help="run a goal through MINI OS")
    run.add_argument("--goal", required=True, help="goal description")
    run.add_argument("--deadline", type=int, default=None, help="deadline in seconds")
    run.add_argument("--threshold", type=float, default=0.7, help="success threshold")
    run.add_argument("--json", action="store_true", help="print full GoalResult as JSON")
    run.add_argument("--wake", action="append", default=[], help="wake a sleeping mini before run")

    return parser.parse_args()


def cli_action(goal_result):
    if goal_result.timed_out:
        return "retry_with_less_minis"
    if goal_result.status == "success":
        return "commit"
    if goal_result.final_score < 0.4:
        return "retry_with_alt_minis"
    return "retry_same"


def main():
    args = parse_args()

    if args.cmd != "run":
        return

    if args.wake:
        awake_minis(args.wake)


    goal_request = {
        "goal_id": "cli",
        "description": args.goal,
        "success_threshold": args.threshold,
        "context": {},
    }
    if args.deadline is not None:
        goal_request["context"]["deadline_sec"] = args.deadline

    result = handle_goal_request(goal_request)
    stats = faded_xp_stats()
    ema_avg = apply_ema(stats["avg"], alpha=0.3)
    preferred_minis = filter_awake(sorted(ema_avg, key=ema_avg.get, reverse=True))

    action = cli_action(result)

    if args.json:
        print(
            json.dumps(
                {
                    "action": action,
                    "preferred_minis": preferred_minis,
                    "goal_result": result.__dict__,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    print("ACTION:", action)
    print("STATUS:", result.status, "(timed_out:", result.timed_out, ")")
    print("FINAL SCORE:", round(result.final_score, 3))
    print("PREFERRED MINIS:", ", ".join(preferred_minis) or "--")
    print("TRACE:", result.trace_ref)

    post_run(result.top_contributors, ema_avg, result.timed_out)


if __name__ == "__main__":
    main()
