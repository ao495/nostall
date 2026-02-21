"""Attach and persist structure-selection metrics for runtime analysis."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, MutableMapping


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _normalize_failure_cause(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, Mapping):
        return {
            "law_reject": [],
            "sigma_drop": [],
            "cost_spike": [],
            "mini_bias": {"mini_id": "", "ratio": 0.0},
            "structure_mismatch": [],
        }

    law_reject = [str(x) for x in raw.get("law_reject", []) if str(x)]
    structure_mismatch = [str(x) for x in raw.get("structure_mismatch", []) if str(x)]

    sigma_drop = []
    for item in raw.get("sigma_drop", []):
        if not isinstance(item, Mapping):
            continue
        sigma_drop.append(
            {
                "node": str(item.get("node") or ""),
                "delta": _safe_float(item.get("delta"), 0.0),
            }
        )

    cost_spike = []
    for item in raw.get("cost_spike", []):
        if not isinstance(item, Mapping):
            continue
        before = _safe_float(item.get("cost_before"), 0.0)
        after = _safe_float(item.get("cost_after"), 0.0)
        cost_spike.append(
            {
                "node": str(item.get("node") or ""),
                "cost_before": before,
                "cost_after": after,
                "delta": after - before,
            }
        )

    mini_bias_raw = raw.get("mini_bias")
    if isinstance(mini_bias_raw, Mapping):
        mini_bias = {
            "mini_id": str(mini_bias_raw.get("mini_id") or ""),
            "ratio": _safe_float(mini_bias_raw.get("ratio"), 0.0),
        }
    else:
        mini_bias = {"mini_id": "", "ratio": 0.0}

    return {
        "law_reject": law_reject,
        "sigma_drop": sigma_drop,
        "cost_spike": cost_spike,
        "mini_bias": mini_bias,
        "structure_mismatch": structure_mismatch,
    }


def _dominant_failure_cause(failure_cause: Mapping[str, Any]) -> str:
    law_count = len(failure_cause.get("law_reject", []))
    sigma_mag = sum(abs(_safe_float(x.get("delta"), 0.0)) for x in failure_cause.get("sigma_drop", []))
    cost_mag = sum(max(0.0, _safe_float(x.get("delta"), 0.0)) for x in failure_cause.get("cost_spike", []))
    mismatch_count = len(failure_cause.get("structure_mismatch", []))
    mini_ratio = _safe_float(failure_cause.get("mini_bias", {}).get("ratio"), 0.0)
    scored = {
        "law_reject": law_count,
        "sigma_drop": sigma_mag,
        "cost_spike": cost_mag,
        "structure_mismatch": mismatch_count,
        "mini_bias": mini_ratio,
    }
    top = max(scored.items(), key=lambda kv: kv[1])
    return top[0] if top[1] > 0 else "none"


def attach_structure_metrics(
    ultra_payload: MutableMapping[str, Any],
    structure_result: Mapping[str, Any] | None,
) -> MutableMapping[str, Any]:
    """Attach normalized structure metrics to ultra payload."""
    if not structure_result:
        return ultra_payload
    ultra_payload["structure_avg_sigma"] = _safe_float(structure_result.get("avg_sigma"), 0.0)
    ultra_payload["structure_law_score"] = _safe_float(structure_result.get("law_score"), 0.0)
    ultra_payload["structure_cost"] = _safe_float(structure_result.get("cost"), 0.0)
    ultra_payload["structure_drift_after"] = _safe_float(structure_result.get("drift_after"), 0.0)
    ultra_payload["structure_success"] = bool(structure_result.get("success", False))
    ultra_payload["structure_failure_cause"] = _normalize_failure_cause(
        structure_result.get("failure_cause")
    )
    return ultra_payload


def persist_structure_metrics(
    log_path: Path,
    ultra_payload: Mapping[str, Any],
    context: Mapping[str, Any] | None = None,
) -> None:
    """Append one structure metrics row to JSONL."""
    failure_cause = _normalize_failure_cause(ultra_payload.get("structure_failure_cause"))
    sigma_deltas = [abs(_safe_float(x.get("delta"), 0.0)) for x in failure_cause.get("sigma_drop", [])]
    cost_deltas = [max(0.0, _safe_float(x.get("delta"), 0.0)) for x in failure_cause.get("cost_spike", [])]

    row = {
        "timestamp": datetime.now().isoformat(),
        "structure_strategy_mode": ultra_payload.get("structure_strategy_mode"),
        "structure_selected_mode": ultra_payload.get("structure_selected_mode"),
        "router_selected_mode": ultra_payload.get("router_selected_mode"),
        "router_default_mode": ultra_payload.get("router_default_mode"),
        "router_reason": ultra_payload.get("router_reason"),
        "router_dominant_cause": ultra_payload.get("router_dominant_cause"),
        "router_confidence": ultra_payload.get("router_confidence"),
        "avg_sigma": ultra_payload.get("structure_avg_sigma"),
        "law_score": ultra_payload.get("structure_law_score"),
        "cost": ultra_payload.get("structure_cost"),
        "drift_after": ultra_payload.get("structure_drift_after"),
        "success": ultra_payload.get("structure_success"),
        "failure_cause": failure_cause,
        "failure_law_reject_count": len(failure_cause.get("law_reject", [])),
        "failure_sigma_drop_avg": (sum(sigma_deltas) / len(sigma_deltas)) if sigma_deltas else 0.0,
        "failure_cost_spike_avg": (sum(cost_deltas) / len(cost_deltas)) if cost_deltas else 0.0,
        "failure_mini_bias_ratio": _safe_float(failure_cause.get("mini_bias", {}).get("ratio"), 0.0),
        "failure_structure_mismatch_count": len(failure_cause.get("structure_mismatch", [])),
        "failure_dominant_cause": _dominant_failure_cause(failure_cause),
    }
    if context:
        row.update(context)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, ensure_ascii=False) + "\n")
