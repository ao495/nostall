from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


PolicyMode = Literal["auto", "structure-first", "constraint-first", "hybrid", "safety-first", "exploration"]


class MiniReasonerMeta(BaseModel):
    max_attempts: int = Field(default=3, ge=1, le=5)
    policy_mode: PolicyMode = "auto"


class MiniReasonerInput(BaseModel):
    task: str
    constraints: Dict[str, Any] = Field(default_factory=dict)
    context: Dict[str, Any] = Field(default_factory=dict)
    meta: MiniReasonerMeta = Field(default_factory=MiniReasonerMeta)


class MiniReasonerResult(BaseModel):
    conclusion: str
    explanation: str
    structured: Dict[str, Any]


class MiniReasonerScores(BaseModel):
    coherence: Optional[float] = None
    drift: Optional[float] = None
    stability: Optional[float] = None
    reward_gain: Optional[float] = None


class ReasoningTraceItem(BaseModel):
    step: str
    detail: str


class MiniReasonerOutput(BaseModel):
    result: MiniReasonerResult
    scores: MiniReasonerScores
    trace: List[ReasoningTraceItem]
    meta: Dict[str, Any] = Field(default_factory=dict)

