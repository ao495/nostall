import uuid

from .mini_types import ProblemStruct


class ProblemMini:
    MINI_ID = "ProblemMini"

    def run(self, raw_task: str) -> ProblemStruct:
        return ProblemStruct(
            problem_id=str(uuid.uuid4()),
            problem_type=self._classify(raw_task),
            raw_task=raw_task,
            success_criteria={"completed": True},
        )

    def _classify(self, raw_task: str) -> str:
        if "修正" in raw_task or "fix" in raw_task.lower():
            return "bugfix"
        return "general"
