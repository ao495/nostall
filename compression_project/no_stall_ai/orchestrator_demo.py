from pathlib import Path
import json

from ema_utils import apply_ema
from mini_core.orchestrator_interface import handle_goal_request
from mini_core.xp_stats_fade import faded_xp_stats
from mini_sleep import filter_awake, post_run

HISTORY = Path("orchestrator_history.jsonl")


def orchestrate(goal_request: dict):
    stats = faded_xp_stats()
    ema_avg = apply_ema(stats["avg"], alpha=0.3)
    preferred_minis = filter_awake(sorted(ema_avg, key=ema_avg.get, reverse=True))
    if preferred_minis:
        print("Preferred minis this run:", preferred_minis)

    result = handle_goal_request(goal_request)

    if result.status == "success":
        action = "commit"
    elif result.final_score < 0.4:
        action = "retry_with_alt_minis"
    elif result.status == "timeout":
        action = "retry_with_less_minis"
    else:
        action = "retry_same"

    print("ACTION:", action)
    print("XP SUMMARY:", result.xp_summary)

    HISTORY.write_text("", encoding="utf-8") if not HISTORY.exists() else None
    with HISTORY.open("a", encoding="utf-8") as f:
        f.write(json.dumps({
            "goal_id": result.goal_id,
            "action": action,
            "final_score": result.final_score,
            "xp_summary": result.xp_summary,
            "trace_ref": result.trace_ref,
            "preferred_minis": preferred_minis,
            "status": result.status,
            "timed_out": result.timed_out,
            "contributions": result.contributions,
        }) + "\n")

    post_run(result.top_contributors, ema_avg, result.timed_out)
    return action


if __name__ == "__main__":
    orchestrate({
        "goal_id": "demo",
        "description": "テスト目標",
        "success_threshold": 0.7,
        "context": {"task_type": "code", "deadline_sec": 30},
    })
