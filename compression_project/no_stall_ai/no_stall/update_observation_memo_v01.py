from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from .update_manager_v01 import UpdateManagerV01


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


def _build_evidence_from_shadow(shadow_results: List[Dict[str, Any]]) -> Dict[str, float | int]:
    sample_count = len(shadow_results)
    passed_count = sum(1 for row in shadow_results if _safe_bool(row.get("passed"), False))
    regression_count = sum(1 for row in shadow_results if _safe_float(row.get("delta"), 0.0) < 0.0)
    mean_delta = (
        sum(_safe_float(row.get("delta"), 0.0) for row in shadow_results) / sample_count
        if sample_count
        else 0.0
    )
    return {
        "sample_count": sample_count,
        "improvement_rate": round((passed_count / sample_count) if sample_count else 0.0, 6),
        "regression_rate": round((regression_count / sample_count) if sample_count else 0.0, 6),
        "mean_delta": round(mean_delta, 6),
    }


def build_update_observation_memo(
    *,
    manager: UpdateManagerV01,
    update_id: str,
) -> Dict[str, Any]:
    row = manager.get_update(update_id)
    if row is None:
        raise KeyError(f"unknown update_id: {update_id}")

    shadow_results = [item for item in row.get("shadow_results", []) if isinstance(item, dict)]
    evidence = _build_evidence_from_shadow(shadow_results)

    last_evaluation = row.get("last_evaluation") if isinstance(row.get("last_evaluation"), dict) else None
    decision = "not_evaluated"
    reason_codes: List[str] = []
    if last_evaluation is not None:
        decision = str(last_evaluation.get("verdict", "not_evaluated"))
        reason_codes = [str(code) for code in last_evaluation.get("reason_codes", [])]
    else:
        reason_codes.append("not_evaluated")
        if evidence["sample_count"] == 0:
            reason_codes.append("no_shadow_results")

    memo = {
        "output_version": "update_observation_memo_v01",
        "source": "update_observation_memo_v01",
        "generated_at": _utc_now(),
        "update_id": str(update_id),
        "layer": str(row.get("layer", "")),
        "decision": decision,
        "reason_codes": reason_codes,
        "summary": "update observation memo generated from UpdateManagerV01",
        "evidence": evidence,
    }
    return memo


def write_update_observation_memo(
    *,
    manager: UpdateManagerV01,
    update_id: str,
    output_dir: Path | str = "reports/update_observation",
) -> Path:
    memo = build_update_observation_memo(manager=manager, update_id=update_id)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    output_path = out_dir / f"{update_id}.json"
    output_path.write_text(json.dumps(memo, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    return output_path
