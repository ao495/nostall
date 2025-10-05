import csv
import os
from datetime import datetime

RECOVERY_LOG = "logs/recovery_trace_{date}.csv"

def trace_event(record_id, input_len, initial_mode, initial_status,
                recovery_step, recovery_mode, retry_count,
                final_status, notes=""):
    """1件ごとのリカバリ試行をトレース保存"""
    date = datetime.now().strftime("%Y-%m-%d")
    log_path = RECOVERY_LOG.format(date=date)
    os.makedirs(os.path.dirname(log_path), exist_ok=True)

    header = ["ts","record_id","input_len","initial_mode","initial_status",
              "recovery_step","recovery_mode","retry_count","final_status","notes"]
    ts = datetime.now().isoformat()

    row = [ts, record_id, input_len, initial_mode, initial_status,
           recovery_step, recovery_mode, retry_count, final_status, notes]

    write_header = not os.path.exists(log_path)
    with open(log_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if write_header:
            writer.writerow(header)
        writer.writerow(row)

def recover_failed_rows(rows, run_fn, fallback_order):
    """失敗行を別モードで再処理し結果を返す"""
    recovered = []
    for row in rows:
        rid = row.get("id")
        input_text = row.get("input_text")
        input_len = len(input_text)
        for step, mode in enumerate(fallback_order, start=1):
            res = run_fn(mode, input_text)
            trace_event(rid, input_len, row["mode"], row["status"],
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
                recovered.append(rec)
                break
    return recovered
