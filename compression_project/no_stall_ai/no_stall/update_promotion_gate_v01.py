from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Mapping


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def evaluate_update_promotion_gate(
    *,
    promotion_input: Mapping[str, Any],
    min_samples_for_decision: int = 5,
    min_improvement_rate_for_go: float = 0.70,
    max_regression_rate_for_go: float = 0.20,
) -> Dict[str, Any]:
    update_id = str(promotion_input.get("update_id", "")).strip()
    candidate_decision = str(promotion_input.get("candidate_decision", "")).strip().lower()
    reason_codes = promotion_input.get("reason_codes")
    reason_codes_list = reason_codes if isinstance(reason_codes, list) else []

    evidence_raw = promotion_input.get("evidence")
    evidence = evidence_raw if isinstance(evidence_raw, Mapping) else {}

    sample_count = _safe_int(evidence.get("sample_count"), 0)
    improvement_rate = _safe_float(evidence.get("improvement_rate"), 0.0)
    regression_rate = _safe_float(evidence.get("regression_rate"), 0.0)

    decision = "candidate"
    reason = "insufficient_signal"

    if sample_count < min_samples_for_decision:
        decision = "candidate"
        reason = "sample_count_below_threshold"
    elif regression_rate > max_regression_rate_for_go:
        decision = "hold"
        reason = "regression_rate_above_threshold"
    elif improvement_rate >= min_improvement_rate_for_go:
        decision = "go"
        reason = "improvement_rate_meets_threshold"
    else:
        decision = "candidate"
        reason = "improvement_rate_below_threshold"

    # Keep gate independent from control actions. candidate_decision is a hint only.
    return {
        "update_id": update_id,
        "decision": decision,
        "reason": reason,
        "source": "update_promotion_gate_v01",
        "generated_at": _utc_now(),
        "input_summary": {
            "candidate_decision": candidate_decision,
            "reason_codes": list(reason_codes_list),
            "sample_count": sample_count,
            "improvement_rate": improvement_rate,
            "regression_rate": regression_rate,
        },
    }


def evaluate_update_promotion_gate_from_file(
    *,
    promotion_input_path: Path | str,
    output_dir: Path | str = "reports/update_promotion_gate",
    min_samples_for_decision: int = 5,
    min_improvement_rate_for_go: float = 0.70,
    max_regression_rate_for_go: float = 0.20,
) -> Path:
    src = Path(promotion_input_path)
    payload = json.loads(src.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("promotion input payload must be a JSON object")

    result = evaluate_update_promotion_gate(
        promotion_input=payload,
        min_samples_for_decision=min_samples_for_decision,
        min_improvement_rate_for_go=min_improvement_rate_for_go,
        max_regression_rate_for_go=max_regression_rate_for_go,
    )

    update_id = str(result.get("update_id", "")).strip() or "unknown_update"
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{update_id}.json"
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    return out_path
