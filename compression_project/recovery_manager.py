import csv
import os
import sys
from datetime import datetime
from typing import List, Dict, Tuple, Callable

RECOVERY_LOG_TRACE = "logs/recovery_trace_{date}.csv"
FAILED_CASES_LOG = "logs/failed_cases_{date}.csv"

def trace_event(record_id, input_len, initial_mode, initial_status,
                recovery_step, recovery_mode, retry_count,
                final_status, notes=""):
    """1件ごとのリカバリ試行をトレース保存"""
    date = datetime.now().strftime("%Y-%m-%d")
    log_path = RECOVERY_LOG_TRACE.format(date=date)
    os.makedirs(os.path.dirname(log_path), exist_ok=True)

    header = ["ts", "record_id", "input_len", "initial_mode", "initial_status",
              "recovery_step", "recovery_mode", "retry_count", "final_status", "notes"]
    ts = datetime.now().isoformat()

    row = [ts, record_id, input_len, initial_mode, initial_status,
           recovery_step, recovery_mode, retry_count, final_status, notes]

    write_header = not os.path.exists(log_path)
    with open(log_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if write_header:
            writer.writerow(header)
        writer.writerow(row)

def _get_failure_reason(tags: List[str]) -> str:
    """Extract a concise failure reason from tags."""
    priority_reasons = {
        "data_loss": "data_loss",
        "unbalanced_brackets": "unbalanced_brackets",
        "high_digits_ratio": "high_digits_ratio",
        "high_symbols_ratio": "high_symbols_ratio",
        "empty_output": "empty_output",
        "failed": "generic_failure",
        "skip": "skipped",
    }
    for tag, reason in priority_reasons.items():
        if tag in tags:
            return reason
    return "unknown"

def recover_failed_rows(rows: List[Dict], run_fn: Callable, fallback_order: List[str]) -> Tuple[List[Dict], List[Dict]]:
    """失敗行を別モードで再処理し、リカバリ結果とログを返す"""
    recovered_rows = []
    recovery_attempts_log = []

    for row in rows:
        rid = row.get("id")
        input_text = row.get("input_text", "")
        
        log_entry = {
            "id": rid,
            "mode": row.get("mode", "unknown"),
            "category": row.get("category", "unknown"), # Assuming category might be added later
            "text_excerpt": input_text[:50] + "..." if len(input_text) > 50 else input_text,
            "reason": _get_failure_reason(row.get("tags", [])),
            "recovery_status": "attempted"
        }

        is_recovered = False
        for step, mode in enumerate(fallback_order, start=1):
            res = run_fn(mode, input_text)
            trace_event(rid, len(input_text), row.get("mode"), row.get("status"),
                        step, mode, step, "success" if res["success"] else "failed")
            if res["success"]:
                rec = dict(row)
                rec.update({
                    "mode": mode,
                    "status": "recovered",
                    "compressed": res["compressed"],
                    "rate": res["rate"],
                    "tags": res["tags"]
                })
                recovered_rows.append(rec)
                log_entry["recovery_status"] = "success"
                is_recovered = True
                break
        
        if not is_recovered:
            log_entry["recovery_status"] = "failed"

        recovery_attempts_log.append(log_entry)

    return recovered_rows, recovery_attempts_log

def write_failed_cases_log(log_dir: str, recovery_logs: List[Dict]):
    """リカバリ試行のログをCSVファイルに書き出す"""
    if not recovery_logs:
        return

    date = datetime.now().strftime("%Y-%m-%d")
    log_path = os.path.join(log_dir, f"failed_cases_{date}.csv")
    os.makedirs(os.path.dirname(log_path), exist_ok=True)

    header = ["id", "mode", "category", "text_excerpt", "reason", "recovery_status"]
    
    write_header = not os.path.exists(log_path)
    with open(log_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=header)
        if write_header:
            writer.writeheader()
        writer.writerows(recovery_logs)
    print(f"Wrote {len(recovery_logs)} failed cases to {log_path}", file=sys.stderr)