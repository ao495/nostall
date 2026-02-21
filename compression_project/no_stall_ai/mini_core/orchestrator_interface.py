from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
import logging

from mini_core.decomposition_run import execute_goal
from mini_core.orchestrator_types import GoalRequest, GoalResult, TopContributor
from mini_core.xp_logger import log_xp
from nostall_os.mini_limit_detector import MiniLimitDetector
from orchestrator_code_adapter import execute_code_task

LOG_PATH = Path("xp_log.jsonl")
LOGGER = logging.getLogger(__name__)
LIMIT_DETECTOR = MiniLimitDetector()


def _detect_role(description: str) -> str:
    lowered = description.lower()
    if "analysis" in lowered:
        return "analysis"
    if "solution" in lowered:
        return "solution"
    return "unknown"


def _decide_status(final_score: float, threshold: float, timed_out: bool) -> str:
    if timed_out:
        return "timeout"
    if final_score >= threshold:
        return "success"
    if final_score < 0.4:
        return "retry_with_diff"
    return "retry_same"


def handle_goal_request(request: dict) -> GoalResult:
    goal_request = GoalRequest(
        goal_id=request.get("goal_id", str(uuid4())),
        description=request["description"],
        success_threshold=request.get("success_threshold", 0.6),
        context=request.get("context", {}),
    )

    limit_event = LIMIT_DETECTOR.latest_limit_event()
    if LIMIT_DETECTOR.should_limit():
        LOGGER.warning(
            "Mini limit alert (%s); enforcing single-mini topology.", limit_event.get("signals")
        )
        context_dict = goal_request.context or {}
        if not isinstance(context_dict, dict):
            context_dict = dict(context_dict)
        context_dict.setdefault("mini_limit_alert", limit_event)
        context_dict.setdefault("preferred_topology", "single")
        context_dict.setdefault("max_minis", 1)
        goal_request.context = context_dict

    if goal_request.context.get("task_type") == "code":
        verdict, trace_ref, safety = execute_code_task(
            goal_request.goal_id,
            goal_request.description,
            goal_request.context.get("deadline_sec"),
        )
        timed_out = verdict.status == "TIMEOUT"
        status = verdict.status
        if safety and safety.get("safety_score", 1.0) < 0.4:
            status = "RETRY_UNSAFE"

        xp_summary = {
            mini: round(xp, 3) for mini, xp in verdict.xp_distribution.items()
        }

        top_contributors = [
            TopContributor(mini_id=mini, xp=round(xp, 3), role="code")
            for mini, xp in sorted(
                verdict.xp_distribution.items(), key=lambda item: -item[1]
            )
        ]

        return GoalResult(
            goal_id=goal_request.goal_id,
            final_score=verdict.score,
            status=status,
            xp_summary=xp_summary,
            top_contributors=top_contributors,
            trace_ref=trace_ref,
            timed_out=timed_out,
            contributions=verdict.trace.get("contributions", {}),
        )

    result = execute_goal(goal_request)
    merge_result = result["merge_result"]
    xp_share = result["xp_share"]
    xp_summary_before = result["xp_summary"]
    run_xp_by_mini = result["run_xp_by_mini"]
    xp_records = result["xp_records"]
    subtasks = result["subtasks"]
    timed_out = result["timed_out"]

    status = _decide_status(
        merge_result.final_score, goal_request.success_threshold, timed_out
    )

    trace_ref = f"{LOG_PATH.name}#{datetime.now(timezone.utc).isoformat()}"

    for record in xp_records:
        contribution_ratio = merge_result.contribution.get(record["subtask_id"], 0.0)
        log_xp(
            record["xp_packet"],
            goal_id=goal_request.goal_id,
            subtask_id=record["subtask_id"],
            contribution_ratio=contribution_ratio,
            status=status,
            timed_out=timed_out,
            trace_ref=trace_ref,
        )

    combined_minis = set(xp_summary_before) | set(run_xp_by_mini)
    final_summary = {}
    for mini in combined_minis:
        final_summary[mini] = round(
            xp_summary_before.get(mini, 0.0) + run_xp_by_mini.get(mini, 0.0), 3
        )

    mini_xp: dict[str, float] = {}
    mini_role: dict[str, str] = {}

    for subtask in subtasks:
        xp_value = xp_share.get(subtask.subtask_id, 0.0)
        mini_xp[subtask.assigned_mini] = mini_xp.get(subtask.assigned_mini, 0.0) + xp_value
        mini_role[subtask.assigned_mini] = _detect_role(subtask.description)

    top_contributors: list[TopContributor] = []
    for mini_id, xp_total in sorted(mini_xp.items(), key=lambda item: -item[1]):
        top_contributors.append(
            TopContributor(
                mini_id=mini_id,
                xp=round(xp_total, 3),
                role=mini_role.get(mini_id, "unknown"),
            )
        )

    return GoalResult(
        goal_id=goal_request.goal_id,
        final_score=merge_result.final_score,
        status=status,
        xp_summary=final_summary,
        top_contributors=top_contributors,
        trace_ref=trace_ref,
        timed_out=timed_out,
        contributions=merge_result.contribution,
    )


def demo_orchestrator() -> None:
    request = {
        "goal_id": str(uuid4()),
        "description": "このコードを修正して",
        "success_threshold": 0.75,
    }
    result = handle_goal_request(request)
    print("GoalResult ->", result)


if __name__ == "__main__":
    demo_orchestrator()
