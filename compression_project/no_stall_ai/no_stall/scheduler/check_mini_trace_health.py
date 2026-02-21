from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_MINI_TRACE_PATH = Path("no_stall/scheduler/mini_decision_trace.jsonl")
DEFAULT_OUTPUT_PATH = Path("no_stall/scheduler/mini_trace_health.json")


def _safe_float(v: Any, default: float | None = None) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                # 壊れた行はプレースホルダとして残し、後段で警告化する
                rows.append({"__parse_error__": True})
                continue
            if isinstance(obj, dict):
                rows.append(obj)
            else:
                rows.append({"__type_error__": True})
    except OSError:
        return []
    return rows


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def check_mini_trace_health(
    *,
    mini_trace_jsonl: Path | None = None,
    output_json: Path | None = None,
    min_recent_rows: int = 1,
    recent_window: int = 20,
) -> Dict[str, Any]:
    trace_path = mini_trace_jsonl or DEFAULT_MINI_TRACE_PATH
    out_path = output_json or DEFAULT_OUTPUT_PATH

    rows = _read_jsonl(trace_path)
    warnings: List[str] = []
    errors: List[str] = []

    parse_errors = sum(1 for r in rows if "__parse_error__" in r)
    type_errors = sum(1 for r in rows if "__type_error__" in r)
    if parse_errors > 0:
        errors.append(f"json_parse_error_lines={parse_errors}")
    if type_errors > 0:
        errors.append(f"non_object_lines={type_errors}")

    valid_rows: List[Dict[str, Any]] = [r for r in rows if "__parse_error__" not in r and "__type_error__" not in r]
    recent_rows = valid_rows[-max(1, recent_window) :]

    if len(recent_rows) < min_recent_rows:
        warnings.append(f"recent_rows_low={len(recent_rows)}<{min_recent_rows}")

    missing_mini_id = 0
    non_numeric_policy_score = 0
    non_numeric_bonus = 0
    non_numeric_selector = 0

    prev_ts = ""
    timestamp_reversed = 0

    policy_vals: List[float] = []
    bonus_vals: List[float] = []
    selector_vals: List[float] = []

    for r in recent_rows:
        mini_id = str(r.get("mini_id", "")).strip()
        if not mini_id:
            missing_mini_id += 1

        p = _safe_float(r.get("scheduler_policy_score"), None)
        b = _safe_float(r.get("scheduler_policy_bonus"), None)
        s = _safe_float(r.get("selector_score"), None)
        if p is None:
            non_numeric_policy_score += 1
        else:
            policy_vals.append(p)
        if b is None:
            non_numeric_bonus += 1
        else:
            bonus_vals.append(b)
        if s is None:
            non_numeric_selector += 1
        else:
            selector_vals.append(s)

        ts = str(r.get("timestamp", "")).strip()
        if ts:
            if prev_ts and ts < prev_ts:
                timestamp_reversed += 1
            prev_ts = ts

    if missing_mini_id > 0:
        errors.append(f"missing_mini_id={missing_mini_id}")
    if non_numeric_policy_score > 0:
        errors.append(f"non_numeric_policy_score={non_numeric_policy_score}")
    if non_numeric_bonus > 0:
        errors.append(f"non_numeric_policy_bonus={non_numeric_bonus}")
    if non_numeric_selector > 0:
        errors.append(f"non_numeric_selector_score={non_numeric_selector}")
    if timestamp_reversed > 0:
        warnings.append(f"timestamp_reversed={timestamp_reversed}")

    avg_policy = (sum(policy_vals) / len(policy_vals)) if policy_vals else 0.0
    avg_bonus = (sum(bonus_vals) / len(bonus_vals)) if bonus_vals else 0.0
    avg_selector = (sum(selector_vals) / len(selector_vals)) if selector_vals else 0.0

    # 明らかな偏りを警告（停止条件ではなくwarning）
    if abs(avg_bonus) > 0.08:
        warnings.append(f"bonus_bias_high={avg_bonus:.4f}")
    if avg_selector < 0.10:
        warnings.append(f"selector_score_low={avg_selector:.4f}")

    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "trace_path": str(trace_path),
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "total_rows": len(valid_rows),
            "recent_rows": len(recent_rows),
            "avg_policy_score_recent": round(avg_policy, 6),
            "avg_policy_bonus_recent": round(avg_bonus, 6),
            "avg_selector_score_recent": round(avg_selector, 6),
        },
    }
    _write_json(out_path, payload)
    return payload


def main() -> None:
    p = argparse.ArgumentParser(description="Check mini decision trace JSONL health.")
    p.add_argument("--mini-trace-jsonl", default=str(DEFAULT_MINI_TRACE_PATH))
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_PATH))
    p.add_argument("--min-recent-rows", type=int, default=1)
    p.add_argument("--recent-window", type=int, default=20)
    args = p.parse_args()

    payload = check_mini_trace_health(
        mini_trace_jsonl=Path(args.mini_trace_jsonl),
        output_json=Path(args.output_json),
        min_recent_rows=args.min_recent_rows,
        recent_window=args.recent_window,
    )
    print(f"mini_trace_health_ok={str(payload.get('ok', False)).lower()}")
    print(f"mini_trace_health={args.output_json}")


if __name__ == "__main__":
    main()

