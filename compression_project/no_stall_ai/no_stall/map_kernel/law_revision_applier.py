from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from .law_revision_guard import DEFAULT_CANDIDATES_PATH, DEFAULT_DECISION_PATH, _read_json
from .map_kernel_state_manager import DEFAULT_STATE_PATH

DEFAULT_APPLY_RESULT_PATH = Path("no_stall/map_kernel/kernel_revision_apply_result.json")


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _law_adjustment_items(candidates: Dict[str, Any]) -> Dict[str, float]:
    raw = candidates.get("fused_adjustments", {})
    if not raw or not isinstance(raw, (dict, list)):
        raw = candidates.get("law_adjustments", {})
    out: Dict[str, float] = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            out[str(k)] = _safe_float(v, 0.0)
        return out
    if isinstance(raw, list):
        for r in raw:
            if not isinstance(r, dict):
                continue
            name = str(r.get("name", "")).strip()
            if not name:
                continue
            out[name] = _safe_float(r.get("delta"), 0.0)
    return out


def _apply_rule_adjustments(state: Dict[str, Any], candidates: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows = candidates.get("rule_adjustments", [])
    if not isinstance(rows, list):
        return []
    rules = state.get("rules", [])
    if not isinstance(rules, list):
        return []

    out: List[Dict[str, Any]] = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        rid = str(r.get("rule_id", "")).strip()
        change = str(r.get("suggested_change", "")).strip()
        if not rid or change not in {"increase_weight", "reduce_weight"}:
            continue
        found = next((x for x in rules if isinstance(x, dict) and str(x.get("id", "")).strip() == rid), None)
        if found is None:
            continue
        old_w = _safe_float(found.get("weight", 1.0), 1.0)
        delta = 0.05 if change == "increase_weight" else -0.05
        new_w = _clip(old_w + delta, 0.0, 2.0)
        found["weight"] = new_w
        out.append({"rule_id": rid, "old_weight": round(old_w, 6), "new_weight": round(new_w, 6), "delta": delta})
    return out


def apply_kernel_revision(
    *,
    kernel_state_path: Path | None = None,
    candidates_path: Path | None = None,
    decision_path: Path | None = None,
    output_state_path: Path | None = None,
    apply_result_path: Path | None = None,
) -> Dict[str, Any]:
    state_path = kernel_state_path or DEFAULT_STATE_PATH
    cand_path = candidates_path or DEFAULT_CANDIDATES_PATH
    dec_path = decision_path or DEFAULT_DECISION_PATH
    out_state = output_state_path or state_path
    out_apply = apply_result_path or DEFAULT_APPLY_RESULT_PATH

    decision = _read_json(dec_path)
    dec = str(decision.get("decision", "")).strip().lower()
    if dec != "approve":
        payload = {
            "applied": False,
            "reason": "decision_not_approve",
            "decision": dec or "unknown",
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        out_apply.parent.mkdir(parents=True, exist_ok=True)
        out_apply.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return payload

    state = _read_json(state_path)
    candidates = _read_json(cand_path)
    laws = state.get("laws", {})
    laws = laws if isinstance(laws, dict) else {}

    applied_laws: List[Dict[str, Any]] = []
    for name, delta in _law_adjustment_items(candidates).items():
        law = laws.get(name)
        if not isinstance(law, dict):
            continue
        old = _safe_float(law.get("weight", 1.0), 1.0)
        new = _clip(old + delta, 0.0, 2.0)
        law["weight"] = new
        applied_laws.append({"name": name, "old_weight": round(old, 6), "new_weight": round(new, 6), "delta": delta})

    applied_rules = _apply_rule_adjustments(state, candidates)

    out_state.parent.mkdir(parents=True, exist_ok=True)
    out_state.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    payload = {
        "applied": True,
        "decision": "approve",
        "updated_laws": applied_laws,
        "updated_rules": applied_rules,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    out_apply.parent.mkdir(parents=True, exist_ok=True)
    out_apply.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Apply approved kernel revision candidates.")
    parser.add_argument("--kernel-state-path", default=str(DEFAULT_STATE_PATH))
    parser.add_argument("--candidates-path", default=str(DEFAULT_CANDIDATES_PATH))
    parser.add_argument("--decision-path", default=str(DEFAULT_DECISION_PATH))
    parser.add_argument("--output-state-path", default=str(DEFAULT_STATE_PATH))
    parser.add_argument("--apply-result-path", default=str(DEFAULT_APPLY_RESULT_PATH))
    args = parser.parse_args()
    result = apply_kernel_revision(
        kernel_state_path=Path(args.kernel_state_path),
        candidates_path=Path(args.candidates_path),
        decision_path=Path(args.decision_path),
        output_state_path=Path(args.output_state_path),
        apply_result_path=Path(args.apply_result_path),
    )
    print(f"kernel_revision_applied={result.get('applied')}")
    print(f"kernel_revision_apply_result={args.apply_result_path}")


if __name__ == "__main__":
    main()
