from dataclasses import dataclass
from typing import Dict


@dataclass
class FinalGoal:
    goal_id: str
    description: str
    success_threshold: float  # 0-1


@dataclass
class SubTask:
    subtask_id: str
    description: str
    assigned_mini: str
    result_score: float = 0.0


@dataclass
class MergeResult:
    goal_id: str
    final_score: float
    contribution: Dict[str, float]
