import uuid

from mini_core.decomposition_types import FinalGoal, SubTask


def decompose_from_goal(goal: FinalGoal) -> list[SubTask]:
    return [
        SubTask(
            subtask_id=str(uuid.uuid4()),
            description=f"{goal.description} (analysis)",
            assigned_mini="AnswerMini",
        ),
        SubTask(
            subtask_id=str(uuid.uuid4()),
            description=f"{goal.description} (solution)",
            assigned_mini="AnswerMini",
        ),
    ]
