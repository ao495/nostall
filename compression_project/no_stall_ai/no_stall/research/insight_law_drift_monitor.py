"""Track lifecycle drift for insight law candidates."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(payload, dict):
                rows.append(payload)
    return rows


def _parse_iso(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    s = value.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _alive_days(first_seen_iso: str, now_dt: datetime) -> int:
    first = _parse_iso(first_seen_iso)
    if first is None:
        return 0
    days = (now_dt - first).total_seconds() / 86400.0
    return max(0, int(days))


@dataclass
class StreakState:
    low_rate_streak: int = 0
    high_rate_streak: int = 0


def _status(
    adoption_rate: float,
    label: str,
    prev: StreakState,
    low_threshold: float,
    high_threshold: float,
) -> tuple[str, StreakState, bool]:
    low_streak = prev.low_rate_streak + 1 if adoption_rate < low_threshold else 0
    high_streak = prev.high_rate_streak + 1 if adoption_rate > high_threshold else 0

    retired = low_streak >= 3
    if retired:
        status = "RETIRED"
    elif high_streak >= 3:
        status = "GROWING"
    elif adoption_rate < low_threshold:
        status = "DECLINE"
    else:
        status = "STABLE"

    # "HIGH" laws are priority targets, but status remains in 4-state model.
    priority = str(label).upper() == "HIGH" and not retired
    return status, StreakState(low_streak, high_streak), priority


def _trend(values: List[float]) -> str:
    if len(values) < 2:
        return "flat"
    if values[-1] > values[0]:
        return "up"
    if values[-1] < values[0]:
        return "down"
    return "flat"


def monitor(
    strength_rows: List[Dict[str, Any]],
    tracker: Dict[str, Any],
    history_rows: List[Dict[str, Any]],
    summary_prev: Dict[str, Any],
    low_threshold: float,
    high_threshold: float,
) -> tuple[List[Dict[str, Any]], Dict[str, Any], List[Dict[str, Any]], Dict[str, int]]:
    now_dt = datetime.now(timezone.utc)
    now_iso = now_dt.isoformat()

    by_law_history: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in history_rows:
        lid = str(row.get("law_id", "")).strip()
        if lid:
            by_law_history[lid].append(row)

    for lid in list(by_law_history.keys()):
        by_law_history[lid] = sorted(
            by_law_history[lid],
            key=lambda x: str(x.get("timestamp", "")),
        )

    prev_summary = summary_prev.get("laws", {})
    success_counts = tracker.get("success_counts", {}) if isinstance(tracker.get("success_counts"), dict) else {}
    total_counts = tracker.get("total_counts", {}) if isinstance(tracker.get("total_counts"), dict) else {}

    history_new: List[Dict[str, Any]] = []
    retired_events: List[Dict[str, Any]] = []

    for item in strength_rows:
        law_id = str(item.get("law_id", "")).strip()
        if not law_id:
            continue

        total = int(_safe_float(total_counts.get(law_id), 0.0))
        success = int(_safe_float(success_counts.get(law_id), 0.0))
        failure = max(0, total - success)
        adoption_rate = success / max(total, 1)

        law_prev_hist = by_law_history.get(law_id, [])
        last = law_prev_hist[-1] if law_prev_hist else {}
        first_seen = ""
        if law_prev_hist:
            first_seen = str(law_prev_hist[0].get("timestamp", ""))
        elif isinstance(prev_summary, dict) and isinstance(prev_summary.get(law_id), dict):
            first_seen = str(prev_summary[law_id].get("first_seen", ""))
        if not first_seen:
            first_seen = now_iso

        prev_rate = _safe_float(last.get("adoption_rate"), adoption_rate)
        if adoption_rate > prev_rate:
            drift_direction = "up"
        elif adoption_rate < prev_rate:
            drift_direction = "down"
        else:
            drift_direction = "flat"

        prev_streak = StreakState(
            low_rate_streak=int(_safe_float(last.get("low_rate_streak"), 0.0)),
            high_rate_streak=int(_safe_float(last.get("high_rate_streak"), 0.0)),
        )
        label = str(item.get("label", "LOW")).upper()
        status, streak, priority = _status(
            adoption_rate=adoption_rate,
            label=label,
            prev=prev_streak,
            low_threshold=low_threshold,
            high_threshold=high_threshold,
        )

        alive_days = _alive_days(first_seen, now_dt)
        row = {
            "timestamp": now_iso,
            "law_id": law_id,
            "strength": round(_safe_float(item.get("strength"), 0.0), 6),
            "label": label,
            "application": total,
            "success": success,
            "failure": failure,
            "adoption_rate": round(adoption_rate, 6),
            "status": status,
            "alive_days": alive_days,
            "drift_direction": drift_direction,
            "is_retired": status == "RETIRED",
            "priority": priority,
            "low_rate_streak": streak.low_rate_streak,
            "high_rate_streak": streak.high_rate_streak,
        }
        history_new.append(row)

        prev_status = str(last.get("status", ""))
        if status == "RETIRED" and prev_status != "RETIRED":
            retired_events.append(
                {
                    "timestamp": now_iso,
                    "law_id": law_id,
                    "label": label,
                    "adoption_rate": round(adoption_rate, 6),
                    "application": total,
                    "success": success,
                    "failure": failure,
                    "alive_days": alive_days,
                    "reason": "adoption_rate_below_threshold_for_3_cycles",
                }
            )

    merged_history = history_rows + history_new
    merged_by_law: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in merged_history:
        lid = str(row.get("law_id", "")).strip()
        if lid:
            merged_by_law[lid].append(row)

    summary_laws: Dict[str, Any] = {}
    status_counts = {"GROWING": 0, "STABLE": 0, "DECLINE": 0, "RETIRED": 0}
    for law_id, rows in merged_by_law.items():
        rows = sorted(rows, key=lambda x: str(x.get("timestamp", "")))
        first_seen = str(rows[0].get("timestamp", ""))
        last_seen = str(rows[-1].get("timestamp", ""))
        strengths = [_safe_float(x.get("strength"), 0.0) for x in rows]
        rates = [_safe_float(x.get("adoption_rate"), 0.0) for x in rows[-3:]]
        current = rows[-1]
        current_status = str(current.get("status", "STABLE"))
        status_counts[current_status] = status_counts.get(current_status, 0) + 1
        summary_laws[law_id] = {
            "law_id": law_id,
            "first_seen": first_seen,
            "last_seen": last_seen,
            "history_points": len(rows),
            "current_status": current_status,
            "current_label": str(current.get("label", "LOW")),
            "current_strength": round(_safe_float(current.get("strength"), 0.0), 6),
            "peak_strength": round(max(strengths) if strengths else 0.0, 6),
            "current_adoption_rate": round(_safe_float(current.get("adoption_rate"), 0.0), 6),
            "application_count": int(_safe_float(current.get("application"), 0.0)),
            "success_count": int(_safe_float(current.get("success"), 0.0)),
            "failure_count": int(_safe_float(current.get("failure"), 0.0)),
            "adoption_trend": _trend(rates),
            "drift_direction": str(current.get("drift_direction", "flat")),
            "alive_days": int(_safe_float(current.get("alive_days"), 0.0)),
            "is_retired": bool(current.get("is_retired", False)),
            "priority": bool(current.get("priority", False)),
        }

    summary_payload = {
        "generated_utc": now_iso,
        "count": len(summary_laws),
        "status_counts": status_counts,
        "laws": summary_laws,
        "top_growing": sorted(
            [x for x in summary_laws.values() if x["current_status"] == "GROWING"],
            key=lambda x: (x["current_adoption_rate"], x["history_points"]),
            reverse=True,
        )[:20],
        "retired_count": sum(1 for x in summary_laws.values() if x["is_retired"]),
    }
    return history_new, summary_payload, retired_events, status_counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Build insight law drift metrics.")
    parser.add_argument("--strength-jsonl", default="no_stall/research/insight_law_strength.jsonl")
    parser.add_argument("--tracker-json", default="nostall_os/state/law_application_tracker.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/law_drift_history.jsonl")
    parser.add_argument("--summary-json", default="no_stall/research/law_drift_summary.json")
    parser.add_argument("--retired-jsonl", default="no_stall/research/law_drift_retired.jsonl")
    parser.add_argument("--low-threshold", type=float, default=0.25)
    parser.add_argument("--high-threshold", type=float, default=0.6)
    args = parser.parse_args()

    strength_rows = _read_jsonl(Path(args.strength_jsonl))
    tracker = _read_json(Path(args.tracker_json))
    history_rows = _read_jsonl(Path(args.history_jsonl))
    summary_prev = _read_json(Path(args.summary_json))

    history_new, summary_payload, retired_events, status_counts = monitor(
        strength_rows=strength_rows,
        tracker=tracker,
        history_rows=history_rows,
        summary_prev=summary_prev,
        low_threshold=float(args.low_threshold),
        high_threshold=float(args.high_threshold),
    )

    history_path = Path(args.history_jsonl)
    summary_path = Path(args.summary_json)
    retired_path = Path(args.retired_jsonl)
    history_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    retired_path.parent.mkdir(parents=True, exist_ok=True)

    with history_path.open("a", encoding="utf-8") as f:
        for row in history_new:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    if retired_events:
        with retired_path.open("a", encoding="utf-8") as f:
            for row in retired_events:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    summary_path.write_text(
        json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"history_jsonl={history_path}")
    print(f"summary_json={summary_path}")
    print(f"retired_jsonl={retired_path}")
    print(f"count={summary_payload.get('count', 0)}")
    print(f"status_counts={status_counts}")


if __name__ == "__main__":
    main()
