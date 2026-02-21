from collections import defaultdict
import time
from uuid import uuid4

from mini_core.answer_mini import AnswerMini
from mini_core.decomposition_types import FinalGoal, SubTask
from mini_core.decomposer import decompose_from_goal
from mini_core.merger import merge_and_score
from mini_core.orchestrator_types import GoalRequest
from mini_core.problem_mini import ProblemMini
from mini_core.xp_engine import XPEngine
from mini_core.xp_reader import load_xp_by_mini


def execute_goal(goal_request: GoalRequest):
    goal = FinalGoal(
        goal_id=goal_request.goal_id,
        description=goal_request.description,
        success_threshold=goal_request.success_threshold,
    )

    subtasks: list[SubTask] = decompose_from_goal(goal)
    xp_engine = XPEngine()
    run_xp_by_mini: dict[str, float] = defaultdict(float)
    xp_records: list[dict] = []
    start_time = time.monotonic()
    deadline = goal_request.context.get("deadline_sec")
    timed_out = False

    for subtask in subtasks:
        if deadline is not None and (time.monotonic() - start_time) >= deadline:
            timed_out = True
            break

        problem = ProblemMini().run(subtask.description)
        answer = AnswerMini().run(problem)
        subtask.result_score = answer.answer_score

        xp_packet = xp_engine.calc_xp(
            problem_id=problem.problem_id,
            mini_id=subtask.assigned_mini,
            success=answer.answer_score,
            problem_type=problem.problem_type,
        )

        run_xp_by_mini[subtask.assigned_mini] += xp_packet.xp_delta
        xp_records.append(
            {
                "subtask_id": subtask.subtask_id,
                "xp_packet": xp_packet,
                "assigned_mini": subtask.assigned_mini,
            }
        )

    merge_result = merge_and_score(goal, subtasks)
    xp_by_mini = load_xp_by_mini()

    xp_share: dict[str, float] = {}
    for subtask in subtasks:
        ratio = merge_result.contribution.get(subtask.subtask_id, 0.0)
        xp_share[subtask.subtask_id] = round(
            run_xp_by_mini.get(subtask.assigned_mini, 0.0) * ratio, 3
        )

    return {
        "goal": goal,
        "subtasks": subtasks,
        "merge_result": merge_result,
        "xp_share": xp_share,
        "xp_summary": {mini: round(xp, 3) for mini, xp in xp_by_mini.items()},
        "run_xp_by_mini": run_xp_by_mini,
        "xp_records": xp_records,
        "timed_out": timed_out,
    }


def run_goal_pipeline(goal_description: str = "このコードを修正して") -> None:
    goal_request = GoalRequest(
        goal_id=str(uuid4()),
        description=goal_description,
        success_threshold=0.75,
    )
    result = execute_goal(goal_request)

    subtasks = result["subtasks"]
    merge_result = result["merge_result"]
    xp_share = result["xp_share"]

    for subtask in subtasks:
        print(f"Subtask {subtask.subtask_id} ({subtask.description}) -> score {subtask.result_score}")

    print("\nMerge result:", merge_result)
    print("\nXP contribution by subtask:")
    for subtask in subtasks:
        print(
            f"- {subtask.subtask_id} ({subtask.assigned_mini}): "
            f"result {subtask.result_score}, xp {xp_share[subtask.subtask_id]}"
        )


if __name__ == "__main__":
    run_goal_pipeline()
