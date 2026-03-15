from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


DEFAULT_POLICY_PATH = Path("no_stall/reasoning/config/default_policy_v04.json")

FALLBACK_POLICY_V04: Dict[str, Any] = {
    "recovery_max_attempts": 1,
    "recovery_backtrack_steps": 1,
    "subgoal_max_steps": 6,
    "subgoal_max_retries": 0,
    "source": "fallback_v04_default",
    "policy_version": "v04",
}


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except Exception:
        return default


def load_default_policy_v04(path: Path | str | None = None) -> Dict[str, Any]:
    target = Path(path) if path else DEFAULT_POLICY_PATH
    if not target.exists():
        return dict(FALLBACK_POLICY_V04)
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            # generated format: {"policy": {...}} と flat format の両方を許容
            if isinstance(payload.get("policy"), dict):
                policy = dict(payload.get("policy", {}))
            else:
                policy = dict(payload)
            return {
                "recovery_max_attempts": _safe_int(
                    policy.get("recovery_max_attempts", FALLBACK_POLICY_V04["recovery_max_attempts"]),
                    int(FALLBACK_POLICY_V04["recovery_max_attempts"]),
                ),
                "recovery_backtrack_steps": _safe_int(
                    policy.get("recovery_backtrack_steps", FALLBACK_POLICY_V04["recovery_backtrack_steps"]),
                    int(FALLBACK_POLICY_V04["recovery_backtrack_steps"]),
                ),
                "subgoal_max_steps": _safe_int(
                    policy.get("subgoal_max_steps", FALLBACK_POLICY_V04["subgoal_max_steps"]),
                    int(FALLBACK_POLICY_V04["subgoal_max_steps"]),
                ),
                "subgoal_max_retries": _safe_int(
                    policy.get("subgoal_max_retries", FALLBACK_POLICY_V04["subgoal_max_retries"]),
                    int(FALLBACK_POLICY_V04["subgoal_max_retries"]),
                ),
                "source": str(payload.get("source", "loaded_v04_default")),
                "policy_version": str(payload.get("policy_version", "v04")),
                "policy_path": str(target),
            }
    except Exception:
        pass
    return dict(FALLBACK_POLICY_V04)
