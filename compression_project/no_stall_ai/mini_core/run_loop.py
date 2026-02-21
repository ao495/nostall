from mini_core.answer_mini import AnswerMini
from mini_core.problem_mini import ProblemMini
from mini_core.xp_engine import XPEngine
from mini_core.xp_logger import log_xp


def run_loop(raw_task: str = "このコードを修正して") -> None:
    problem = ProblemMini().run(raw_task)
    answer = AnswerMini().run(problem)

    xp_engine = XPEngine()
    xp_packet = xp_engine.calc_xp(
        problem_id=problem.problem_id,
        mini_id=AnswerMini.MINI_ID,
        success=answer.answer_score,
        problem_type=problem.problem_type,
    )

    print("ANSWER:", answer.answer)
    log_xp(xp_packet)
    print("XP:", xp_packet)


if __name__ == "__main__":
    run_loop()
