from dataclasses import dataclass
from typing import Dict


@dataclass
class BuildResult:
    ok: bool
    exit_code: int


@dataclass
class TestResult:
    passed: int
    total: int


@dataclass
class LintResult:
    errors: int
    warnings: int


@dataclass
class DiffResult:
    changed_lines: int
    allowed_lines: int


@dataclass
class EvaluationInput:
    build: BuildResult
    test: TestResult
    lint: LintResult
    diff: DiffResult
    contributions: Dict[str, float]
    deadline_hit: bool


@dataclass
class EvaluationOutput:
    status: str
    score: float
    xp_distribution: Dict[str, int]
    action: str
    trace: Dict[str, object]
