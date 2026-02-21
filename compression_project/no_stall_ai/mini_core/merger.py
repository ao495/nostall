from mini_core.decomposition_types import MergeResult


def merge_and_score(goal, subtasks):
    total = sum(st.result_score for st in subtasks)
    final_score = total / max(len(subtasks), 1)

    contribution = {}
    for st in subtasks:
        contribution[st.subtask_id] = (
            st.result_score / total if total > 0 else 0.0
        )

    return MergeResult(
        goal_id=goal.goal_id,
        final_score=final_score,
        contribution=contribution,
    )
