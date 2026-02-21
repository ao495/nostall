from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence


def _safe_float(value: Any) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _load_history(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if not text:
            continue
        try:
            obj = json.loads(text)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            rows.append(obj)
    return rows


def _normalize_weights(weights: Mapping[str, Any]) -> Dict[str, float]:
    cost = max(0.0, _safe_float(weights.get("cost")) or 0.0)
    sigma = max(0.0, _safe_float(weights.get("sigma")) or 0.0)
    law = max(0.0, _safe_float(weights.get("law")) or 0.0)
    total = cost + sigma + law
    if total <= 1e-12:
        return {"cost": 0.5, "sigma": 0.3, "law": 0.2}
    return {
        "cost": cost / total,
        "sigma": sigma / total,
        "law": law / total,
    }


def _is_improved(prev: Mapping[str, Any], curr: Mapping[str, Any]) -> bool:
    prev_success = _safe_float(prev.get("success_rate"))
    prev_sigma = _safe_float(prev.get("avg_sigma"))
    curr_success = _safe_float(curr.get("success_rate"))
    curr_sigma = _safe_float(curr.get("avg_sigma"))
    if prev_success is None or prev_sigma is None or curr_success is None or curr_sigma is None:
        return False
    non_decreasing = curr_success >= prev_success and curr_sigma >= prev_sigma
    any_strict = curr_success > prev_success or curr_sigma > prev_sigma
    return non_decreasing and any_strict


def improvement_streak(
    mode: str,
    history_rows: Sequence[Mapping[str, Any]],
    current_snapshot: Mapping[str, Any],
) -> int:
    snapshots: List[Mapping[str, Any]] = []
    for row in history_rows:
        if str(row.get("mode") or "") != mode:
            continue
        snap = row.get("summary_snapshot")
        if isinstance(snap, Mapping):
            snapshots.append(snap)
    snapshots.append(current_snapshot)
    if len(snapshots) < 2:
        return 0

    streak = 0
    for i in range(len(snapshots) - 1, 0, -1):
        if _is_improved(snapshots[i - 1], snapshots[i]):
            streak += 1
        else:
            break
    return streak


def decide_mode_update(
    mode: str,
    current: Mapping[str, Any],
    recommended: Mapping[str, Any],
    summary: Mapping[str, Any],
    history_rows: Sequence[Mapping[str, Any]],
    max_delta: float,
    min_improvement_streak: int,
    max_drift_after: float,
    min_law_score: float,
) -> Dict[str, Any]:
    curr = _normalize_weights(current)
    rec = _normalize_weights(recommended)
    delta = {
        "cost": rec["cost"] - curr["cost"],
        "sigma": rec["sigma"] - curr["sigma"],
        "law": rec["law"] - curr["law"],
    }

    snapshot = {
        "success_rate": _safe_float(summary.get("success_rate")),
        "avg_sigma": _safe_float(summary.get("avg_sigma")),
        "avg_law_score": _safe_float(summary.get("avg_law_score")),
        "avg_drift_after": _safe_float(summary.get("avg_drift_after")),
    }

    streak = improvement_streak(mode, history_rows, snapshot)

    delta_ok = all(abs(v) < max_delta for v in delta.values())
    drift_after = snapshot["avg_drift_after"]
    law_score = snapshot["avg_law_score"]
    drift_ok = drift_after is not None and drift_after < max_drift_after
    law_ok = law_score is not None and law_score > min_law_score
    streak_ok = streak >= min_improvement_streak

    apply = delta_ok and drift_ok and law_ok and streak_ok

    return {
        "mode": mode,
        "current": curr,
        "recommended": rec,
        "delta": delta,
        "summary_snapshot": snapshot,
        "guard": {
            "delta_ok": delta_ok,
            "streak_ok": streak_ok,
            "drift_ok": drift_ok,
            "law_ok": law_ok,
            "streak": streak,
            "thresholds": {
                "max_delta": max_delta,
                "min_improvement_streak": min_improvement_streak,
                "max_drift_after": max_drift_after,
                "min_law_score": min_law_score,
            },
        },
        "apply": apply,
    }


def auto_update_structure_modes(
    analysis_json_path: str = "no_stall/reports/structure_weight_correlation.json",
    modes_path: str = "no_stall/config/structure_modes.json",
    update_log_path: str = "nostall_os/strategy_logs/structure_weight_updates.jsonl",
    max_delta: float = 0.12,
    min_improvement_streak: int = 3,
    max_drift_after: float = 0.05,
    min_law_score: float = 0.45,
    apply_changes: bool = True,
) -> Dict[str, Any]:
    analysis_path = Path(analysis_json_path)
    mode_cfg_path = Path(modes_path)
    log_path = Path(update_log_path)

    analysis = _load_json(analysis_path)
    mode_cfg = _load_json(mode_cfg_path)

    current_modes = mode_cfg.get("modes") if isinstance(mode_cfg.get("modes"), dict) else {}
    recommended = analysis.get("recommended_weights") if isinstance(analysis.get("recommended_weights"), dict) else {}
    summary_by_mode = analysis.get("summary_by_mode") if isinstance(analysis.get("summary_by_mode"), dict) else {}

    history_rows = _load_history(log_path)

    decisions: List[Dict[str, Any]] = []
    changed_modes: List[str] = []

    for mode, rec in recommended.items():
        if mode not in current_modes:
            continue
        if not isinstance(rec, Mapping):
            continue
        summary = summary_by_mode.get(mode)
        if not isinstance(summary, Mapping):
            summary = {}

        decision = decide_mode_update(
            mode=mode,
            current=current_modes.get(mode, {}),
            recommended=rec,
            summary=summary,
            history_rows=history_rows,
            max_delta=max_delta,
            min_improvement_streak=min_improvement_streak,
            max_drift_after=max_drift_after,
            min_law_score=min_law_score,
        )
        decisions.append(decision)

        if decision["apply"]:
            current_modes[mode] = decision["recommended"]
            changed_modes.append(mode)

    backup_path = None
    if changed_modes and apply_changes:
        backup_path = mode_cfg_path.with_suffix(mode_cfg_path.suffix + ".bak")
        backup_path.write_text(json.dumps(mode_cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        mode_cfg["modes"] = current_modes
        mode_cfg_path.parent.mkdir(parents=True, exist_ok=True)
        mode_cfg_path.write_text(json.dumps(mode_cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    now = datetime.now(timezone.utc).isoformat()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as f:
        for decision in decisions:
            row = {
                "timestamp": now,
                "analysis_path": str(analysis_path),
                "modes_path": str(mode_cfg_path),
                "apply_changes": apply_changes,
                **decision,
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    return {
        "applied_modes": changed_modes if apply_changes else [],
        "candidate_modes": changed_modes,
        "decision_count": len(decisions),
        "backup_path": str(backup_path) if backup_path else None,
        "log_path": str(log_path),
        "apply_changes": apply_changes,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Auto-tune StructureOS mode weights with safety guards.")
    parser.add_argument("--analysis-json", default="no_stall/reports/structure_weight_correlation.json")
    parser.add_argument("--modes", default="no_stall/config/structure_modes.json")
    parser.add_argument("--update-log", default="nostall_os/strategy_logs/structure_weight_updates.jsonl")
    parser.add_argument("--max-delta", type=float, default=0.12)
    parser.add_argument("--min-improvement-streak", type=int, default=3)
    parser.add_argument("--max-drift-after", type=float, default=0.05)
    parser.add_argument("--min-law-score", type=float, default=0.45)
    parser.add_argument("--apply", action="store_true", help="Apply updates to structure_modes.json")
    parser.add_argument("--dry-run", action="store_true", help="Only evaluate and log, do not update modes")
    args = parser.parse_args()

    apply_changes = True
    if args.dry_run:
        apply_changes = False
    elif args.apply:
        apply_changes = True

    result = auto_update_structure_modes(
        analysis_json_path=args.analysis_json,
        modes_path=args.modes,
        update_log_path=args.update_log,
        max_delta=args.max_delta,
        min_improvement_streak=args.min_improvement_streak,
        max_drift_after=args.max_drift_after,
        min_law_score=args.min_law_score,
        apply_changes=apply_changes,
    )

    print(f"decision_count={result['decision_count']}")
    print(f"candidate_modes={len(result['candidate_modes'])}")
    print(f"applied_modes={len(result['applied_modes'])}")
    print(f"apply_changes={result['apply_changes']}")
    print(f"log_path={result['log_path']}")
    if result["backup_path"]:
        print(f"backup_path={result['backup_path']}")


if __name__ == "__main__":
    main()
