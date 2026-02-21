from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List

from .c_index_v01 import compute_c_index_v01
from .problem_generator_mini_v01 import ProblemGeneratorMiniV01
from .solver_mini_v01 import SolverMiniV01


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


@dataclass
class MiniCycleOrchestratorV01:
    generator: ProblemGeneratorMiniV01
    solver: SolverMiniV01
    max_problems: int = 3

    def run_cycle(self, observation: Dict[str, Any], generation: int) -> Dict[str, Any]:
        before = {
            "drift_likelihood": float(observation.get("drift_likelihood", 0.0) or 0.0),
            "contradiction_count": int(observation.get("contradiction_count", 0) or 0),
        }
        problems = self.generator.generate(observation, max_items=self.max_problems)
        solutions: List[Dict[str, Any]] = []
        contradictions_delta = 0
        drift_delta = 0.0

        for problem in problems:
            solution = self.solver.solve(problem, context={"safe_mode": bool(observation.get("safe_mode", False))})
            solutions.append(solution)
            conf = float(solution.get("confidence", 0.0) or 0.0)
            if conf >= 0.60:
                contradictions_delta -= 1
                drift_delta -= 0.03
            elif conf >= 0.50:
                drift_delta -= 0.01
            else:
                contradictions_delta += 1
                drift_delta += 0.02

        after = {
            "drift_likelihood": _clamp(before["drift_likelihood"] + drift_delta, 0.0, 1.0),
            "contradiction_count": max(0, before["contradiction_count"] + contradictions_delta),
        }
        cycle_record = {
            "version": "v0.1",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "generation_before": int(generation),
            "generation_after": int(generation) + 1,
            "before": before,
            "problems": problems,
            "solutions": solutions,
            "after": after,
            "updates": {
                "drift_delta": drift_delta,
                "contradiction_delta": contradictions_delta,
                "solved_count": sum(1 for s in solutions if float(s.get("confidence", 0.0) or 0.0) >= 0.55),
            },
        }
        c_index_payload = compute_c_index_v01([cycle_record])
        cycle_record["c_index"] = c_index_payload
        return cycle_record


def run_mini_cycle_v01(observation: Dict[str, Any], generation: int, max_problems: int = 3) -> Dict[str, Any]:
    orchestrator = MiniCycleOrchestratorV01(
        generator=ProblemGeneratorMiniV01(),
        solver=SolverMiniV01(),
        max_problems=max_problems,
    )
    return orchestrator.run_cycle(observation, generation=generation)

