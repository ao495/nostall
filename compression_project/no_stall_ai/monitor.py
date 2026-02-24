#!/usr/bin/env python3
"""Lightweight monitor for drift-coupling post-merge smoke runs.

Runs scheduler status -> self_heal (dry) -> build_plan, extracts key fields,
appends a JSONL row to `artifacts/monitor_logs.jsonl` and posts alerts.

Environment variables:
  SLACK_WEBHOOK: optional, when set monitor will post alerts to Slack
  ALERT_ON_WARNING: if set to "1" treat WARNING as alert (post)

Exit codes:
  0 = OK, 1 = WARNING, 2 = ALERT
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

LOG_PATH = Path("artifacts/monitor_logs.jsonl")
EXPECTED_DRIFT_AFTER = 0.020548
DRIFT_TOLERANCE = 0.015  # ±1.5%


def run_cmd(cmd: list[str]) -> int:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc.returncode


def read_json(path: Path) -> Dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def post_slack(webhook: str, text: str) -> None:
    try:
        import requests

        requests.post(webhook, json={"text": text}, timeout=10)
    except Exception:
        pass


def main() -> int:
    # 1) run status
    rc = run_cmd([sys.executable, "-m", "no_stall.scheduler.build_scheduler_status", "--output-json", "no_stall/scheduler/scheduler_status.json"])
    if rc != 0:
        print("build_scheduler_status failed", file=sys.stderr)
    # 2) self heal (dry-run)
    rc2 = run_cmd([sys.executable, "-m", "no_stall.scheduler.scheduler_self_heal", "--status-json", "no_stall/scheduler/scheduler_status.json", "--output-json", "artifacts/monitor_heal.json", "--dry-run"]) 
    if rc2 != 0:
        print("scheduler_self_heal failed", file=sys.stderr)
    # 3) build plan
    rc3 = run_cmd([sys.executable, "-m", "no_stall.scheduler.build_scheduler_plan", "--status-json", "no_stall/scheduler/scheduler_status.json", "--heal-json", "artifacts/monitor_heal.json", "--output-json", "artifacts/monitor_plan.json"]) 
    if rc3 != 0:
        print("build_scheduler_plan failed", file=sys.stderr)

    plan = read_json(Path("artifacts/monitor_plan.json"))
    inputs = plan.get("inputs", {}) if isinstance(plan.get("inputs"), dict) else {}
    decision = plan.get("decision_trace", {}) if isinstance(plan.get("decision_trace"), dict) else {}
    heal_info = decision.get("heal_info", {}) if isinstance(decision.get("heal_info"), dict) else {}

    row = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "drift_coupling_mode": inputs.get("drift_coupling_mode"),
        "drift_coupling_k": inputs.get("drift_coupling_k"),
        "drift_after_coupled": inputs.get("drift_after_coupled"),
        "drift_initial": inputs.get("drift_initial"),
        "heal_priority": decision.get("heal_priority") or heal_info.get("heal_priority"),
    }

    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")

    # evaluation
    mode = (row.get("drift_coupling_mode") or "").strip().lower()
    k = float(row.get("drift_coupling_k") or 0.0)
    after = float(row.get("drift_after_coupled") or -1.0)
    healp = float(row.get("heal_priority") or -1.0)

    status = 0
    alerts: list[str] = []
    # mode must be exp
    if mode != "exp":
        alerts.append(f"unexpected mode={mode}")
        status = max(status, 2)
    # k must be close to 1.05
    if abs(k - 1.05) > 1e-6:
        alerts.append(f"unexpected k={k}")
        status = max(status, 2)
    # after in tolerance
    low = EXPECTED_DRIFT_AFTER * (1.0 - DRIFT_TOLERANCE)
    high = EXPECTED_DRIFT_AFTER * (1.0 + DRIFT_TOLERANCE)
    if after < 0:
        alerts.append("drift_after missing")
        status = max(status, 1)
    elif after < low or after > high:
        alerts.append(f"drift_after out-of-range {after:.6f} (expected {low:.6f}-{high:.6f})")
        status = max(status, 1)

    # heal priority early-warning
    if healp != -1.0 and (healp > 2.3 or healp < 0.9):
        alerts.append(f"heal_priority out-of-early-range={healp}")
        status = max(status, 1)

    # post to slack if alert and webhook provided
    webhook = os.environ.get("SLACK_WEBHOOK")
    treat_warning_as_alert = os.environ.get("ALERT_ON_WARNING") == "1"
    if alerts:
        level = "ALERT" if status == 2 or (status == 1 and treat_warning_as_alert) else "WARNING"
        text = f"[{level}] monitor: {', '.join(alerts)} | ts={row['ts']} mode={mode} k={k} after={after} heal={healp}"
        if webhook and (level == "ALERT" or level == "WARNING"):
            post_slack(webhook, text)
        print(text, file=sys.stderr)

    return status


if __name__ == "__main__":
    sys.exit(main())
