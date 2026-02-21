from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class ProblemStruct:
    problem_id: str
    problem_type: str
    raw_task: str
    success_criteria: Dict[str, Any]


@dataclass
class AnswerResult:
    answer: Any
    answer_score: float  # 0.0 - 1.0
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class XPPacket:
    problem_id: str
    mini_id: str
    success: float
    reuse: int
    generalize: int
    xp_delta: float
