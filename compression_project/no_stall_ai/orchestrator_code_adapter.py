from datetime import datetime, timezone

from evaluation.evaluation_types import EvaluationOutput
from mini_core.xp_logger import log_code_task_xp
from mini_team_pipeline import run_code_pipeline


def execute_code_task(goal_id: str, spec: str, deadline_sec: int | None = None):
    verdict: EvaluationOutput = run_code_pipeline(spec, deadline_hit=False)
    trace_ref = f"code_task#{datetime.now(timezone.utc).isoformat()}"
    timed_out = verdict.status == "TIMEOUT"
    safety = verdict.trace.get("safety", {})

    contributions = verdict.trace.get("contributions", {})
    for mini_id, xp_delta in verdict.xp_distribution.items():
        log_code_task_xp(
            goal_id=goal_id,
            mini_id=mini_id,
            xp_delta=xp_delta,
            contribution_ratio=contributions.get(mini_id, 0.0),
            status=verdict.status,
            timed_out=timed_out,
            trace_ref=trace_ref,
        )

    return verdict, trace_ref, safety
