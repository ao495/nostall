from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


class ParallelDecisionPhaseControllerV061:
    """
    v0.6.1 phase controller
    - phase from equilibrium score
    - 3-hit hold rule to avoid frequent oscillation
    """

    def __init__(self, out_dir: str = "no_stall/parallel_decision/output") -> None:
        base = Path(out_dir)
        base.mkdir(parents=True, exist_ok=True)
        self.state_path = base / "decision_phase_state_v01.json"

    def update(self, equilibrium_score: float) -> Dict[str, Any]:
        state = self._load_state()
        score = self._to_float(equilibrium_score, 0.0)
        candidate = self._phase_from_score(score)
        prev_phase = str(state.get("phase", "")).strip()
        changed = False

        if not prev_phase:
            phase = candidate
            state["phase"] = phase
            state["candidate_phase"] = phase
            state["candidate_streak"] = 1
            state["last_transition"] = datetime.now(timezone.utc).isoformat()
            changed = True
        else:
            phase = prev_phase
            cand_phase = str(state.get("candidate_phase", prev_phase))
            cand_streak = int(state.get("candidate_streak", 0))

            if candidate == prev_phase:
                state["candidate_phase"] = candidate
                state["candidate_streak"] = 1
            else:
                if candidate == cand_phase:
                    cand_streak += 1
                else:
                    cand_phase = candidate
                    cand_streak = 1
                state["candidate_phase"] = cand_phase
                state["candidate_streak"] = cand_streak
                if cand_streak >= 3:
                    phase = candidate
                    state["phase"] = phase
                    state["candidate_phase"] = phase
                    state["candidate_streak"] = 1
                    state["last_transition"] = datetime.now(timezone.utc).isoformat()
                    changed = True

        state["phase_score"] = round(score, 6)
        state["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._save_state(state)

        multiplier = self._phase_multiplier(str(state.get("phase", candidate)))
        return {
            "phase": str(state.get("phase", candidate)),
            "phase_score": round(score, 6),
            "candidate_phase": str(state.get("candidate_phase", candidate)),
            "candidate_streak": int(state.get("candidate_streak", 1)),
            "lr_multiplier": multiplier,
            "last_transition": str(state.get("last_transition", "")),
            "transition_applied": changed,
            "state_path": str(self.state_path),
        }

    @staticmethod
    def _phase_from_score(score: float) -> str:
        if score > 0.75:
            return "stable"
        if score > 0.45:
            return "converging"
        return "exploring"

    @staticmethod
    def _phase_multiplier(phase: str) -> float:
        if phase == "stable":
            return 0.7
        if phase == "converging":
            return 1.0
        return 1.2

    def _load_state(self) -> Dict[str, Any]:
        if not self.state_path.exists():
            return {}
        try:
            obj = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        return obj if isinstance(obj, dict) else {}

    def _save_state(self, state: Dict[str, Any]) -> None:
        self.state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def _to_float(v: Any, default: float = 0.0) -> float:
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        if x != x or x in (float("inf"), float("-inf")):
            return default
        return x

