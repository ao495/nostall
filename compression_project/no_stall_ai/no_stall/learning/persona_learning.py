from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional
from time import time

from .config import (
    LEARNING_ALPHA,
    LEARNING_DRY_RUN,
    LEARNING_ENABLED,
    LEARNING_GOOD_STREAK_N,
    LEARNING_LOG_PATH,
    LEARNING_PROGRESS_EPS,
    LEARNING_STABILITY_EPS,
)


@dataclass
class PersonaLearningState:
    good_streak: int = 0
    last_good_ids: List[str] = field(default_factory=list)


learning_state = PersonaLearningState()


def normalize_weights(weights: Dict[str, float]) -> Dict[str, float]:
    cleaned: Dict[str, float] = {}
    total = 0.0
    for name, value in weights.items():
        try:
            val = float(value)
        except Exception:
            continue
        if val <= 0:
            continue
        cleaned[name] = val
        total += val
    if total <= 0:
        return cleaned
    return {name: val / total for name, val in cleaned.items()}


def build_delta_stats(
    *,
    before_phase: Optional[str],
    after_phase: Optional[str],
    before_drift: Optional[float],
    after_drift: Optional[float],
    before_cp: Optional[float],
    after_cp: Optional[float],
) -> Dict[str, Any]:
    drift_delta = (
        after_drift - before_drift
        if before_drift is not None and after_drift is not None
        else None
    )
    cp_delta = (
        after_cp - before_cp
        if before_cp is not None and after_cp is not None
        else None
    )
    return {
        "before_phase": before_phase,
        "after_phase": after_phase,
        "drift_delta": drift_delta,
        "cp_delta": cp_delta,
    }


def evaluate_stats(stats: Dict[str, Any]) -> Dict[str, str]:
    stability_label = "STABLE_NEUTRAL"
    drift_delta = stats.get("drift_delta")
    if drift_delta is not None:
        if drift_delta < -LEARNING_STABILITY_EPS:
            stability_label = "STABLE_UP"
        elif drift_delta > LEARNING_STABILITY_EPS:
            stability_label = "STABLE_DOWN"

    progress_label = "NO_PROGRESS"
    cp_delta = stats.get("cp_delta")
    if cp_delta is not None:
        if cp_delta > LEARNING_PROGRESS_EPS:
            progress_label = "PROGRESS"
        elif cp_delta < -LEARNING_PROGRESS_EPS:
            progress_label = "REGRESS"

    before_phase = stats.get("before_phase")
    after_phase = stats.get("after_phase")
    phase_label = "PHASE_STATIC"
    if before_phase and after_phase and before_phase != after_phase:
        phase_label = "PHASE_ALIGNED"

    overall = "NEUTRAL_TUNING"
    if stability_label == "STABLE_UP" and progress_label == "PROGRESS" and phase_label == "PHASE_ALIGNED":
        overall = "GOOD_TUNING"
    elif stability_label == "STABLE_DOWN" or progress_label == "REGRESS":
        overall = "BAD_TUNING"

    detail = f"{stability_label}, {progress_label}, {phase_label}"
    return {"label": overall, "detail": detail}


def append_learning_log(entry: Dict[str, Any]) -> None:
    LEARNING_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        with LEARNING_LOG_PATH.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def apply_persona_learning(
    *,
    evaluation_label: str,
    good_event_id: str,
    w_good: Dict[str, float],
    get_current_weights: Callable[[], Dict[str, float]],
    set_current_weights: Callable[[Dict[str, float]], None],
    stats: Dict[str, Any],
) -> None:
    if evaluation_label == "BAD":
        learning_state.good_streak = 0
        learning_state.last_good_ids.clear()
        append_learning_log(
            {
                "type": "persona_learning",
                "action": "halt_on_bad",
                "timestamp": time(),
                "stats": stats,
            }
        )
        return

    if evaluation_label != "GOOD":
        return

    learning_state.good_streak += 1
    learning_state.last_good_ids.append(good_event_id)

    if learning_state.good_streak < LEARNING_GOOD_STREAK_N:
        append_learning_log(
            {
                "type": "persona_learning",
                "action": "good_seen_waiting",
                "good_streak": learning_state.good_streak,
                "event_ids": learning_state.last_good_ids.copy(),
                "timestamp": time(),
            }
        )
        return

    w_old = normalize_weights(get_current_weights())
    w_target = normalize_weights(w_good)
    alpha = LEARNING_ALPHA
    w_new = {}
    keys = set(w_old) | set(w_target)
    for key in keys:
        w_new[key] = w_old.get(key, 0.0) + alpha * (
            w_target.get(key, 0.0) - w_old.get(key, 0.0)
        )
    w_new = normalize_weights(w_new)

    payload = {
        "type": "persona_learning",
        "action": "apply" if LEARNING_ENABLED and not LEARNING_DRY_RUN else "dry_run",
        "alpha": alpha,
        "old_weights": w_old,
        "target_weights": w_target,
        "new_weights": w_new,
        "stats": stats,
        "source_events": learning_state.last_good_ids[-LEARNING_GOOD_STREAK_N :],
        "timestamp": time(),
    }
    append_learning_log(payload)

    if LEARNING_ENABLED and not LEARNING_DRY_RUN:
        set_current_weights(w_new)

    learning_state.good_streak = 0
    learning_state.last_good_ids.clear()
