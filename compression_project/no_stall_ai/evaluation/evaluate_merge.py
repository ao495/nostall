from .evaluation_types import EvaluationInput, EvaluationOutput
from .evaluators import eval_build, eval_test, eval_lint, eval_diff
from .scorer import compute_score
from .xp_distributor import distribute_xp


def evaluate(input: EvaluationInput):
    if input.deadline_hit:
        status = "TIMEOUT"
        score = 0.0
    elif not eval_build(input.build):
        status = "FAIL_BUILD"
        score = 0.0
    else:
        parts = {
            "build": 1.0,
            "test": eval_test(input.test),
            "lint": eval_lint(input.lint),
            "diff": eval_diff(input.diff),
        }
        score = compute_score(parts)

        if parts["test"] < 1.0:
            status = "FAIL_TEST"
        elif parts["lint"] < 1.0:
            status = "FAIL_LINT"
        elif parts["diff"] < 1.0:
            status = "FAIL_DIFF"
        else:
            status = "SUCCESS"

    action = (
        "commit"
        if status == "SUCCESS" and score >= 0.85
        else "fix"
        if status in ("FAIL_TEST", "FAIL_LINT", "FAIL_DIFF")
        else "retry"
    )

    xp = distribute_xp(status, score, input.contributions)

    return EvaluationOutput(
        status=status,
        score=score,
        xp_distribution=xp,
        action=action,
        trace={
            "deadline_hit": input.deadline_hit,
            "contributions": input.contributions,
        },
    )
