from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional


_VERDICT_GO = "go"
_VERDICT_HOLD = "hold"
_VERDICT_CANDIDATE = "candidate"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "on"}
    return default


@dataclass
class ShadowThresholds:
    min_samples: int = 5
    min_improvement_rate: float = 0.60
    max_regression_rate: float = 0.20
    min_mean_delta: float = 0.0


class UpdateManagerV01:
    """Behavior-level update manager with shadow evaluation and promotion gate."""

    def __init__(self, registry_path: Path | str) -> None:
        self.registry_path = Path(registry_path)
        self._state: Dict[str, Any] = self._load_state()

    def _default_state(self) -> Dict[str, Any]:
        return {
            "version": "update_manager_v01",
            "updated_at": _utc_now(),
            "active_by_layer": {},
            "updates": {},
            "events": [],
        }

    def _load_state(self) -> Dict[str, Any]:
        if not self.registry_path.exists():
            return self._default_state()
        try:
            payload = json.loads(self.registry_path.read_text(encoding="utf-8"))
        except Exception:
            return self._default_state()
        if not isinstance(payload, dict):
            return self._default_state()
        state = self._default_state()
        state.update(payload)
        if not isinstance(state.get("updates"), dict):
            state["updates"] = {}
        if not isinstance(state.get("active_by_layer"), dict):
            state["active_by_layer"] = {}
        if not isinstance(state.get("events"), list):
            state["events"] = []
        return state

    def save(self) -> None:
        self._state["updated_at"] = _utc_now()
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        self.registry_path.write_text(
            json.dumps(self._state, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )

    def _append_event(self, event_type: str, payload: Mapping[str, Any]) -> Dict[str, Any]:
        event = {
            "timestamp": _utc_now(),
            "event_type": event_type,
            **dict(payload),
        }
        self._state.setdefault("events", []).append(event)
        return event

    def register_update(
        self,
        *,
        layer: str,
        artifact_path: str,
        candidate_version: str,
        base_version: str,
        update_id: Optional[str] = None,
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        normalized_layer = str(layer).strip() or "policy"
        normalized_candidate = str(candidate_version).strip() or "unknown"
        normalized_base = str(base_version).strip() or "unknown"
        if update_id is None:
            update_id = f"{normalized_layer}:{normalized_candidate}:{int(datetime.now(timezone.utc).timestamp())}"

        row = {
            "update_id": str(update_id),
            "layer": normalized_layer,
            "artifact_path": str(artifact_path),
            "candidate_version": normalized_candidate,
            "base_version": normalized_base,
            "metadata": dict(metadata or {}),
            "status": "registered",
            "registered_at": _utc_now(),
            "last_verdict": _VERDICT_CANDIDATE,
            "shadow_results": [],
            "applied_at": None,
            "rollback_at": None,
            "rollback_reason": "",
            "rollback_target": None,
        }
        self._state.setdefault("updates", {})[row["update_id"]] = row
        self._append_event("update_registered", {"update_id": row["update_id"], "layer": normalized_layer})
        self.save()
        return dict(row)

    def get_update(self, update_id: str) -> Optional[Dict[str, Any]]:
        row = self._state.get("updates", {}).get(str(update_id))
        if not isinstance(row, dict):
            return None
        return dict(row)

    def record_shadow_result(
        self,
        *,
        update_id: str,
        sample_id: str,
        baseline_score: float,
        candidate_score: float,
        passed: Optional[bool] = None,
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        row = self._state.get("updates", {}).get(str(update_id))
        if not isinstance(row, dict):
            raise KeyError(f"unknown update_id: {update_id}")

        delta = _safe_float(candidate_score) - _safe_float(baseline_score)
        result = {
            "timestamp": _utc_now(),
            "sample_id": str(sample_id),
            "baseline_score": _safe_float(baseline_score),
            "candidate_score": _safe_float(candidate_score),
            "delta": delta,
            "passed": _safe_bool(passed, default=delta >= 0.0),
            "metadata": dict(metadata or {}),
        }
        row.setdefault("shadow_results", []).append(result)
        row["status"] = "shadowing"
        self._append_event(
            "shadow_result_recorded",
            {
                "update_id": str(update_id),
                "sample_id": str(sample_id),
                "delta": round(delta, 6),
                "passed": bool(result["passed"]),
            },
        )
        self.save()
        return dict(result)

    def evaluate_shadow(
        self,
        *,
        update_id: str,
        thresholds: Optional[ShadowThresholds] = None,
    ) -> Dict[str, Any]:
        row = self._state.get("updates", {}).get(str(update_id))
        if not isinstance(row, dict):
            raise KeyError(f"unknown update_id: {update_id}")

        conf = thresholds or ShadowThresholds()
        shadow_results = [item for item in row.get("shadow_results", []) if isinstance(item, dict)]
        sample_count = len(shadow_results)
        passed_count = sum(1 for item in shadow_results if _safe_bool(item.get("passed"), False))
        improvement_rate = (passed_count / sample_count) if sample_count else 0.0
        regression_count = sum(1 for item in shadow_results if _safe_float(item.get("delta"), 0.0) < 0.0)
        regression_rate = (regression_count / sample_count) if sample_count else 0.0
        mean_delta = (
            sum(_safe_float(item.get("delta"), 0.0) for item in shadow_results) / sample_count
            if sample_count
            else 0.0
        )

        reason_codes: List[str] = []
        verdict = _VERDICT_HOLD
        if sample_count < conf.min_samples:
            verdict = _VERDICT_CANDIDATE
            reason_codes.append("sample_count_below_threshold")
        else:
            if improvement_rate < conf.min_improvement_rate:
                reason_codes.append("improvement_rate_below_threshold")
            if regression_rate > conf.max_regression_rate:
                reason_codes.append("regression_rate_above_threshold")
            if mean_delta < conf.min_mean_delta:
                reason_codes.append("mean_delta_below_threshold")
            if not reason_codes:
                verdict = _VERDICT_GO
                reason_codes.append("shadow_gate_passed")

        row["last_verdict"] = verdict
        row["status"] = "candidate" if verdict == _VERDICT_CANDIDATE else verdict
        verdict_row = {
            "update_id": str(update_id),
            "verdict": verdict,
            "reason_codes": reason_codes,
            "sample_count": sample_count,
            "improvement_rate": round(improvement_rate, 6),
            "regression_rate": round(regression_rate, 6),
            "mean_delta": round(mean_delta, 6),
            "thresholds": {
                "min_samples": conf.min_samples,
                "min_improvement_rate": conf.min_improvement_rate,
                "max_regression_rate": conf.max_regression_rate,
                "min_mean_delta": conf.min_mean_delta,
            },
            "evaluated_at": _utc_now(),
        }
        row["last_evaluation"] = verdict_row
        self._append_event("shadow_evaluated", verdict_row)
        self.save()
        return dict(verdict_row)

    def apply_update(self, *, update_id: str) -> Dict[str, Any]:
        row = self._state.get("updates", {}).get(str(update_id))
        if not isinstance(row, dict):
            raise KeyError(f"unknown update_id: {update_id}")
        if str(row.get("last_verdict", "")) != _VERDICT_GO:
            raise ValueError("update is not eligible for apply (verdict is not go)")

        layer = str(row.get("layer", "policy")).strip() or "policy"
        active_by_layer = self._state.setdefault("active_by_layer", {})
        previous_active = active_by_layer.get(layer)

        rollback_target = None
        if isinstance(previous_active, dict):
            rollback_target = {
                "update_id": previous_active.get("update_id"),
                "version": previous_active.get("candidate_version"),
                "artifact_path": previous_active.get("artifact_path"),
            }

        active = {
            "update_id": row.get("update_id"),
            "candidate_version": row.get("candidate_version"),
            "artifact_path": row.get("artifact_path"),
            "applied_at": _utc_now(),
        }
        active_by_layer[layer] = active

        row["status"] = "active"
        row["applied_at"] = active["applied_at"]
        row["rollback_target"] = rollback_target

        event = self._append_event(
            "update_applied",
            {
                "update_id": row.get("update_id"),
                "layer": layer,
                "candidate_version": row.get("candidate_version"),
                "rollback_target": rollback_target,
            },
        )
        self.save()
        return dict(event)

    def rollback_update(self, *, update_id: str, reason: str) -> Dict[str, Any]:
        row = self._state.get("updates", {}).get(str(update_id))
        if not isinstance(row, dict):
            raise KeyError(f"unknown update_id: {update_id}")
        if str(row.get("status", "")) != "active":
            raise ValueError("rollback is allowed only for active updates")

        layer = str(row.get("layer", "policy")).strip() or "policy"
        rollback_target = row.get("rollback_target") if isinstance(row.get("rollback_target"), dict) else None
        active_by_layer = self._state.setdefault("active_by_layer", {})

        if rollback_target and rollback_target.get("update_id"):
            target_update_id = str(rollback_target.get("update_id"))
            target_row = self._state.get("updates", {}).get(target_update_id)
            if isinstance(target_row, dict):
                target_row["status"] = "active"
                target_row["applied_at"] = _utc_now()
                active_by_layer[layer] = {
                    "update_id": target_update_id,
                    "candidate_version": target_row.get("candidate_version"),
                    "artifact_path": target_row.get("artifact_path"),
                    "applied_at": target_row["applied_at"],
                }
            else:
                active_by_layer.pop(layer, None)
        else:
            active_by_layer.pop(layer, None)

        row["status"] = "rolled_back"
        row["rollback_at"] = _utc_now()
        row["rollback_reason"] = str(reason)

        event = self._append_event(
            "update_rolled_back",
            {
                "update_id": row.get("update_id"),
                "layer": layer,
                "reason": str(reason),
                "restored_update_id": rollback_target.get("update_id") if rollback_target else None,
            },
        )
        self.save()
        return dict(event)

    def get_active(self, layer: str) -> Optional[Dict[str, Any]]:
        row = self._state.get("active_by_layer", {}).get(str(layer))
        if not isinstance(row, dict):
            return None
        return dict(row)

    def get_state(self) -> Dict[str, Any]:
        return json.loads(json.dumps(self._state))
