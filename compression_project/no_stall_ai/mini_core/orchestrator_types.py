from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class GoalRequest:
    goal_id: str
    description: str
    success_threshold: float
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TopContributor:
    mini_id: str
    xp: float
    role: str


@dataclass
class GoalResult:
    goal_id: str
    final_score: float
    status: str
    xp_summary: Dict[str, float]
    top_contributors: List[TopContributor]
    trace_ref: str
    timed_out: bool
    contributions: Dict[str, float]
