from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from .adapters.ui_map_adapter_v01 import build_ui_map_from_state_v01, state_digest_v01
from .decide_action_v21 import build_action_trace_v21, decide_action_v21
from .goals.ui_goal_map_v01 import (
    evaluate_goal_match_v01,
    goal_next_targets_v01,
    goal_success_v01,
    parse_goal_to_map_v01,
)


def run_ui_cycle_v21(
    state: Dict[str, Any],
    goal: str,
    *,
    parallel: bool = True,
    strict: bool = False,
    v21_defaults_path: Optional[Path] = None,
) -> Dict[str, Any]:
    goal_map = parse_goal_to_map_v01(goal)
    ui_map = build_ui_map_from_state_v01(state, goal=goal, strict=strict)
    decision = decide_action_v21(
        ui_map=ui_map,
        goal=goal,
        parallel=parallel,
        v21_defaults_path=v21_defaults_path,
    )
    best = decision.get("best_action", {})
    trace = build_action_trace_v21(
        ui_map=ui_map,
        action=best if isinstance(best, dict) else {},
        decision_metrics=decision.get("metrics", {}),
        after_state_digest=state_digest_v01(state),
    )
    goal_match = evaluate_goal_match_v01(ui_map=ui_map, goal_map=goal_map)
    goal_success = goal_success_v01(
        action=best if isinstance(best, dict) else {},
        goal_map=goal_map,
    )
    next_targets = goal_next_targets_v01(ui_map=ui_map, goal_map=goal_map)
    return {
        "goal_map": goal_map,
        "goal_match": goal_match,
        "goal_success": goal_success,
        "goal_next_targets": next_targets,
        "ui_map": ui_map,
        "decision": decision,
        "trace": trace,
        "executor_stub": {
            "mode": "mock",
            "command": f"{best.get('type', 'noop')}({best.get('node_id', 'none')})"
            if isinstance(best, dict)
            else "noop(none)",
        },
    }
