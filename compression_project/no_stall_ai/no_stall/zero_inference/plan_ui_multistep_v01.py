from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from .policy_loader_v04 import load_default_policy_v04
from .plan_ui_actions_v01 import (
    ExecuteActionFn,
    ObserveNextStateFn,
    StateDict,
    plan_ui_actions_v01,
)


def _tokenize(text: str) -> List[str]:
    normalized = str(text).lower().replace("_", " ").replace("-", " ")
    return [x for x in normalized.split() if x]


def _safe_state(value: Any) -> StateDict:
    if isinstance(value, dict):
        return dict(value)
    return {}


def decompose_goal_to_subgoals_v01(goal: str) -> List[str]:
    goal_l = str(goal).strip().lower()
    tokens = set(_tokenize(goal_l))

    if "2fa" in goal_l or ("two" in tokens and "factor" in tokens):
        return [
            "toggle two factor authentication",
            "save settings",
            "confirm save",
        ]

    if "change language" in goal_l and ("apply" in tokens or "confirm" in tokens):
        return [
            "open general tab",
            "change language to target",
            "save settings",
            "confirm save",
        ]

    if tokens.intersection({"ok", "yes", "accept", "apply", "confirm", "proceed"}):
        return ["save settings", "confirm save"]

    return [goal_l]


def _append_jsonl(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")


def plan_ui_multistep_v01(
    initial_state: StateDict,
    goal: str,
    *,
    max_subgoals: int = 6,
    per_subgoal_max_steps: Optional[int] = None,
    per_subgoal_max_retries: Optional[int] = None,
    parallel: bool = True,
    strict: bool = False,
    v21_defaults_path: Optional[Path] = None,
    policy_v04_path: Optional[Path] = None,
    execute_action_fn: Optional[ExecuteActionFn] = None,
    observe_next_state_fn: Optional[ObserveNextStateFn] = None,
    chain_trace_jsonl_path: Optional[Path] = None,
    recovery_max_attempts: Optional[int] = None,
    recovery_backtrack_steps: Optional[int] = None,
) -> Dict[str, Any]:
    state = _safe_state(initial_state)
    subgoals = decompose_goal_to_subgoals_v01(goal)
    subgoals = subgoals[: max(1, int(max_subgoals))]
    policy_v04 = load_default_policy_v04(policy_v04_path)

    effective_per_subgoal_max_steps = (
        int(per_subgoal_max_steps)
        if per_subgoal_max_steps is not None
        else int(policy_v04.get("subgoal_max_steps", 6))
    )
    effective_per_subgoal_max_retries = (
        int(per_subgoal_max_retries)
        if per_subgoal_max_retries is not None
        else int(policy_v04.get("subgoal_max_retries", 0))
    )
    effective_recovery_max_attempts = (
        int(recovery_max_attempts)
        if recovery_max_attempts is not None
        else int(policy_v04.get("recovery_max_attempts", 1))
    )
    effective_recovery_backtrack_steps = (
        int(recovery_backtrack_steps)
        if recovery_backtrack_steps is not None
        else int(policy_v04.get("recovery_backtrack_steps", 1))
    )

    if chain_trace_jsonl_path is not None:
        chain_trace_jsonl_path.parent.mkdir(parents=True, exist_ok=True)
        chain_trace_jsonl_path.write_text("", encoding="utf-8")

    chain_steps: List[Dict[str, Any]] = []
    recovery_events: List[Dict[str, Any]] = []
    status = "success"
    failed_subgoal = ""
    state_history: List[StateDict] = [state]
    recoveries_used = 0

    idx = 0
    while idx < len(subgoals):
        subgoal = subgoals[idx]
        result = plan_ui_actions_v01(
            initial_state=state,
            goal=subgoal,
            max_steps=max(1, int(effective_per_subgoal_max_steps)),
            max_retries_per_step=max(0, int(effective_per_subgoal_max_retries)),
            parallel=parallel,
            strict=strict,
            v21_defaults_path=v21_defaults_path,
            execute_action_fn=execute_action_fn,
            observe_next_state_fn=observe_next_state_fn,
        )
        plan_state = _safe_state(result.get("plan_state"))
        step_entry = {
            "index": idx + 1,
            "subgoal": subgoal,
            "status": str(plan_state.get("status", "")),
            "step_count": int(plan_state.get("step_count", 0) or 0),
            "last_success_mode": str(plan_state.get("last_success_mode", "")),
        }
        chain_steps.append(step_entry)
        if chain_trace_jsonl_path is not None:
            _append_jsonl(chain_trace_jsonl_path, step_entry)

        if step_entry["status"] != "success":
            if recoveries_used >= max(0, int(effective_recovery_max_attempts)):
                status = "failed"
                failed_subgoal = subgoal
                break

            recoveries_used += 1
            recovery_event: Dict[str, Any] = {
                "recovery_index": recoveries_used,
                "failed_index": idx + 1,
                "failed_subgoal": subgoal,
                "failed_status": step_entry["status"],
            }

            # v0.1 policy #1: same-subgoal retry with expanded retry budget
            retry_result = plan_ui_actions_v01(
                initial_state=state,
                goal=subgoal,
                max_steps=max(1, int(effective_per_subgoal_max_steps)),
                max_retries_per_step=max(0, int(effective_per_subgoal_max_retries)) + 2,
                parallel=parallel,
                strict=strict,
                v21_defaults_path=v21_defaults_path,
                execute_action_fn=execute_action_fn,
                observe_next_state_fn=observe_next_state_fn,
            )
            retry_plan_state = _safe_state(retry_result.get("plan_state"))
            recovery_event["same_subgoal_retry_status"] = str(retry_plan_state.get("status", ""))

            if str(retry_plan_state.get("status", "")) == "success":
                state = _safe_state(retry_result.get("final_state", state))
                state_history.append(state)
                recovery_event["policy"] = "same_subgoal_retry"
                recovery_event["status"] = "success"
                recovery_events.append(recovery_event)
                if chain_trace_jsonl_path is not None:
                    _append_jsonl(chain_trace_jsonl_path, {"recovery": recovery_event})
                idx += 1
                continue

            # v0.1 policy #2: one-step backtrack
            backtrack_steps = max(1, int(effective_recovery_backtrack_steps))
            if idx > 0:
                back_to = max(0, idx - backtrack_steps)
                state = _safe_state(state_history[back_to])
                chain_steps = chain_steps[:back_to]
                state_history = state_history[: back_to + 1]
                recovery_event["policy"] = "backtrack"
                recovery_event["status"] = "retrying"
                recovery_event["back_to_index"] = back_to + 1
                recovery_events.append(recovery_event)
                if chain_trace_jsonl_path is not None:
                    _append_jsonl(chain_trace_jsonl_path, {"recovery": recovery_event})
                idx = back_to
                continue

            status = "failed"
            failed_subgoal = subgoal
            recovery_event["policy"] = "none"
            recovery_event["status"] = "failed"
            recovery_events.append(recovery_event)
            if chain_trace_jsonl_path is not None:
                _append_jsonl(chain_trace_jsonl_path, {"recovery": recovery_event})
            break

        state = _safe_state(result.get("final_state", state))
        state_history.append(state)
        idx += 1

    response: Dict[str, Any] = {
        "status": status,
        "goal": goal,
        "subgoals": subgoals,
        "chain_steps": chain_steps,
        "recovery_events": recovery_events,
        "final_state": state,
        "policy_v04": {
            "policy_path": str(policy_v04_path) if policy_v04_path else "",
            "resolved_recovery_max_attempts": int(effective_recovery_max_attempts),
            "resolved_recovery_backtrack_steps": int(effective_recovery_backtrack_steps),
            "resolved_subgoal_max_steps": int(effective_per_subgoal_max_steps),
            "resolved_subgoal_max_retries": int(effective_per_subgoal_max_retries),
            "source": str(policy_v04.get("source", "")),
            "policy_version": str(policy_v04.get("policy_version", "v04")),
        },
    }
    if chain_trace_jsonl_path is not None:
        response["chain_trace_jsonl"] = str(chain_trace_jsonl_path)
    if failed_subgoal:
        response["failed_subgoal"] = failed_subgoal
    return response
