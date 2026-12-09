#!/usr/bin/env python3
"""
monitor_escalations.py - escalations.log を監視して新規エスカレーションをデスクトップ通知

Usage:
  # バックグラウンド常時監視（新規エスカレーション検出時に通知）
  python monitor_escalations.py --watch

  # 未読エスカレーションをチェック（1回実行して終了）
  python monitor_escalations.py --check

  # キャッシュファイルをリセット
  python monitor_escalations.py --reset
"""

import json
import sys
import argparse
from pathlib import Path
from datetime import datetime, timezone
import time

try:
    from plyer import notification
    HAS_PLYER = True
except ImportError:
    HAS_PLYER = False


# ============================================================================
# Constants
# ============================================================================

ESCALATIONS_LOG = "reports/nostall_os/loopheal/escalations.log"
ESCALATION_STATE = "reports/nostall_os/loopheal/.escalation_monitor_state"


# ============================================================================
# Desktop Notification (with fallback)
# ============================================================================

def send_notification(title: str, message: str, timeout: int = 10) -> None:
    """Send desktop notification via plyer or print fallback"""
    if HAS_PLYER:
        try:
            notification.notify(
                title=title,
                message=message,
                timeout=timeout,
                app_name="NoStall LoopHeal"
            )
        except Exception as e:
            print(f"[NOTIFICATION FAILED] {title}: {message}")
            print(f"  Error: {e}")
    else:
        # Fallback: Print to console
        print("\n" + "=" * 80)
        print(f"[ESCALATION ALERT] {title}")
        print("=" * 80)
        print(message)
        print("=" * 80 + "\n")


# ============================================================================
# State Management
# ============================================================================

def load_state() -> dict:
    """Load last processed line number and timestamp"""
    state_path = Path(ESCALATION_STATE)
    if state_path.exists():
        try:
            with open(state_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass

    return {"last_line": 0, "last_timestamp": None}


def save_state(state: dict) -> None:
    """Save last processed line number and timestamp"""
    state_path = Path(ESCALATION_STATE)
    state_path.parent.mkdir(parents=True, exist_ok=True)

    with open(state_path, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def reset_state() -> None:
    """Reset monitoring state"""
    state_path = Path(ESCALATION_STATE)
    if state_path.exists():
        state_path.unlink()
    print("[OK] Escalation monitor state reset")


# ============================================================================
# Log Monitoring
# ============================================================================

def check_new_escalations() -> list:
    """Check for new escalation entries since last check"""
    log_path = Path(ESCALATIONS_LOG)
    if not log_path.exists():
        return []

    state = load_state()
    last_line = state.get("last_line", 0)

    with open(log_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    new_escalations = []

    for i, line in enumerate(lines[last_line:], start=last_line):
        line = line.strip()
        if not line:
            continue

        # Parse escalation log format: [timestamp] LEVEL: key=value pairs
        escalation = parse_escalation_line(line)
        if escalation:
            new_escalations.append(escalation)

    # Update state
    if lines:
        state["last_line"] = len(lines)
        state["last_timestamp"] = datetime.now(timezone.utc).isoformat() + "Z"
        save_state(state)

    return new_escalations


def parse_escalation_line(line: str) -> dict:
    """Parse escalation log line into structured data"""
    # Format: [2026-05-10T08:18:43Z] WARNING: ESCALATE_HUMAN: alert=... severity=... reason=...

    if not line.startswith("["):
        return None

    try:
        # Extract timestamp
        timestamp_end = line.index("]")
        timestamp = line[1:timestamp_end]

        # Rest of line
        rest = line[timestamp_end + 2:]  # Skip "] "

        # Parse key=value pairs
        parts = rest.split(": ", 1)
        level = parts[0]

        details = {}
        if len(parts) > 1:
            kv_pairs = parts[1].split(": ", 1)
            details["type"] = kv_pairs[0]

            if len(kv_pairs) > 1:
                # Parse remaining key=value pairs
                for pair in kv_pairs[1].split(" "):
                    if "=" in pair:
                        k, v = pair.split("=", 1)
                        details[k] = v

        return {
            "timestamp": timestamp,
            "level": level,
            **details
        }
    except Exception as e:
        return None


# ============================================================================
# Main Monitoring
# ============================================================================

def check_mode() -> None:
    """One-time check for new escalations"""
    escalations = check_new_escalations()

    if not escalations:
        print("[OK] No new escalations detected")
        return

    print(f"\n[ALERT] {len(escalations)} new escalation(s) detected:\n")

    for i, esc in enumerate(escalations, 1):
        timestamp = esc.get("timestamp", "???")
        alert_type = esc.get("alert", "unknown")
        severity = esc.get("severity", "WARNING")
        reason = esc.get("reason", "unknown")
        observed = esc.get("observed", "N/A")
        threshold = esc.get("threshold", "N/A")

        message = (
            f"Alert: {alert_type}\n"
            f"Severity: {severity}\n"
            f"Observed: {observed}, Threshold: {threshold}\n"
            f"Reason: {reason}"
        )

        print(f"{i}. [{timestamp}]")
        print(f"   {message}\n")

        # Send notification
        send_notification(
            title=f"NoStall ESCALATION: {alert_type} ({severity})",
            message=message,
            timeout=15
        )


def watch_mode(check_interval: int = 5) -> None:
    """Continuously watch for escalations"""
    print(f"[OK] Monitoring escalations.log (check every {check_interval}s)")
    print("     Press Ctrl+C to stop\n")

    try:
        while True:
            escalations = check_new_escalations()

            if escalations:
                print(f"\n[{datetime.now().strftime('%H:%M:%S')}] {len(escalations)} escalation(s) detected!")

                for esc in escalations:
                    alert_type = esc.get("alert", "unknown")
                    severity = esc.get("severity", "WARNING")
                    message = (
                        f"Alert: {alert_type}\n"
                        f"Severity: {severity}"
                    )

                    send_notification(
                        title=f"NoStall ESCALATION: {alert_type}",
                        message=message,
                        timeout=15
                    )

            time.sleep(check_interval)

    except KeyboardInterrupt:
        print("\n[OK] Monitoring stopped")


# ============================================================================
# Main
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Monitor escalations.log and send desktop notifications"
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Continuously watch for escalations (default: one-time check)"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="One-time check for new escalations (default behavior)"
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Reset monitoring state and exit"
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=5,
        help="Check interval in seconds (for --watch mode, default: 5)"
    )

    args = parser.parse_args()

    if args.reset:
        reset_state()
        return 0

    if args.watch:
        watch_mode(check_interval=args.interval)
    else:
        # Default: check mode
        check_mode()

    return 0


if __name__ == "__main__":
    sys.exit(main())
