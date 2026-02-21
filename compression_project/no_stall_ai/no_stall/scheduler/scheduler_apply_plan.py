from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_PLAN_PATH = Path("no_stall/scheduler/scheduler_plan.json")
DEFAULT_STATUS_PATH = Path("no_stall/scheduler/scheduler_status.json")
DEFAULT_HEAL_PATH = Path("no_stall/scheduler/scheduler_heal_result.json")
DEFAULT_ZERO_API_PATH = Path("no_stall/map_kernel/zero_api_daily_stats.json")
DEFAULT_OUTPUT_PATH = Path("no_stall/scheduler/scheduler_apply_result.json")


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _safe_int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _apply_task_time(task_name: str, hhmm: str) -> int:
    proc = subprocess.run(
        ["schtasks", "/change", "/tn", task_name, "/st", hhmm],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return proc.returncode


def apply_scheduler_plan_guarded(
    *,
    plan_json: Path | None = None,
    status_json: Path | None = None,
    heal_json: Path | None = None,
    zero_api_json: Path | None = None,
    output_json: Path | None = None,
    simulate: bool = False,
) -> Path:
    plan = _read_json(plan_json or DEFAULT_PLAN_PATH)
    status = _read_json(status_json or DEFAULT_STATUS_PATH)
    heal = _read_json(heal_json or DEFAULT_HEAL_PATH)
    zero = _read_json(zero_api_json or DEFAULT_ZERO_API_PATH)
    out = output_json or DEFAULT_OUTPUT_PATH
    out.parent.mkdir(parents=True, exist_ok=True)

    old = _read_json(out)
    attempt_log = old.get("attempt_log", [])
    if not isinstance(attempt_log, list):
        attempt_log = []
    today = _today()
    already = {
        str(x.get("task", ""))
        for x in attempt_log
        if isinstance(x, dict) and str(x.get("date", "")) == today
    }

    avg_conf = _safe_float(((zero.get("zero_api_summary") or {}).get("avg_confidence", 0.0)), 0.0)
    recent_failures = _safe_int(((status.get("summary") or {}).get("failed", 0)), 0) + _safe_int(
        ((heal.get("summary") or {}).get("retry_failed", 0)), 0
    )
    guard_ok = avg_conf >= 0.60 and recent_failures == 0

    proposed = plan.get("proposed_changes", [])
    if not isinstance(proposed, list):
        proposed = []

    applied: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    apply_errors = 0

    for c in proposed:
        if not isinstance(c, dict):
            continue
        task = str(c.get("task", ""))
        shift = _safe_int(c.get("shift_minutes", 0), 0)
        target = str(c.get("recommended_time", ""))

        if not task:
            continue
        if task in already:
            skipped.append({"task": task, "reason": "already_applied_today"})
            continue
        if not guard_ok:
            skipped.append({"task": task, "reason": "guard_not_satisfied"})
            continue
        if abs(shift) != 15:
            skipped.append({"task": task, "reason": "shift_out_of_guard_range"})
            continue

        code = 0 if simulate else _apply_task_time(task, target)
        if code == 0:
            applied.append({"task": task, "new_time": target, "shift_minutes": shift})
            attempt_log.append({"task": task, "date": today})
            already.add(task)
        else:
            apply_errors += 1
            skipped.append({"task": task, "reason": f"apply_failed_exit_{code}"})

    mode = "proposal_only"
    decision = "hold"
    if guard_ok and applied and apply_errors == 0:
        mode = "auto_apply_guarded"
        decision = "approve"
    elif guard_ok and apply_errors > 0:
        # Failure-safe fallback.
        mode = "proposal_only"
        decision = "fallback_to_proposal_only"

    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "decision": decision,
        "mode": mode,
        "guard": {
            "avg_confidence": avg_conf,
            "recent_failures": recent_failures,
            "conditions": {"avg_confidence_gte_0_60": avg_conf >= 0.60, "recent_failures_eq_0": recent_failures == 0},
        },
        "applied": applied,
        "skipped": skipped,
        "summary": {
            "proposed_total": len(proposed),
            "applied_count": len(applied),
            "skipped_count": len(skipped),
            "apply_errors": apply_errors,
        },
        "attempt_log": attempt_log[-4000:],
        "notes": "Auto-apply is guarded and limited to ±15min, once per task per day.",
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # Attempt to annotate latest scheduler decision with applied schedule changes (non-fatal)
    try:
        decision_path = Path("no_stall/scheduler/evolution_control_decision.json")
        if decision_path.exists():
            dec = _read_json(decision_path)
            signals = dec.get("signals", {}) if isinstance(dec.get("signals"), dict) else {}
            # record applied and skipped lists for auditing
            signals["applied_schedule_changes"] = payload.get("applied", [])
            signals["skipped_schedule_changes"] = payload.get("skipped", [])
            dec["signals"] = signals
            decision_path.write_text(json.dumps(dec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except Exception:
        pass
    return out


def main() -> None:
    p = argparse.ArgumentParser(description="Apply Scheduler OS plan with v1.5 guards.")
    p.add_argument("--plan-json", default=str(DEFAULT_PLAN_PATH))
    p.add_argument("--status-json", default=str(DEFAULT_STATUS_PATH))
    p.add_argument("--heal-json", default=str(DEFAULT_HEAL_PATH))
    p.add_argument("--zero-api-json", default=str(DEFAULT_ZERO_API_PATH))
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_PATH))
    p.add_argument("--simulate", action="store_true", help="Do not call schtasks; record as success.")
    args = p.parse_args()
    out = apply_scheduler_plan_guarded(
        plan_json=Path(args.plan_json),
        status_json=Path(args.status_json),
        heal_json=Path(args.heal_json),
        zero_api_json=Path(args.zero_api_json),
        output_json=Path(args.output_json),
        simulate=bool(args.simulate),
    )
    print(f"scheduler_apply_result={out}")


if __name__ == "__main__":
    main()
