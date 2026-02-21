from .mini_types import AnswerResult, ProblemStruct


class AnswerMini:
    MINI_ID = "AnswerMini"

    def run(self, problem: ProblemStruct) -> AnswerResult:
        answer = f"Solution for: {problem.raw_task}"
        score = self._self_eval(answer, problem)

        return AnswerResult(
            answer=answer,
            answer_score=score,
            metadata={"used_problem_type": problem.problem_type},
        )

    def _self_eval(self, answer: str, problem: ProblemStruct) -> float:
        return 0.6
