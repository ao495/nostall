import csv
from pathlib import Path
from typing import Callable, Dict, List
import os
from datetime import datetime

def write_logs_and_summary(results: List[Dict], mode: str, elapsed_time: float, recovery_log: List[Dict] = [], output_format: str = "both", output_base_dir: Path = Path("logs")):
    if LOGS_DISABLED: return
    today = datetime.now().date().isoformat()

    # Write Row Log
    if output_format in ["both", "csv"]:
        row_log_path = output_base_dir / f"{mode}_{today}.csv"
        with row_log_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            header = ["id", "input", "compressed", "ratio", "success", "recovered", "recovery_source", "min_rule_applied"]
            writer.writerow(header)
            for r in results: writer.writerow([r.get(k, "") for k in header])

    # Write Rule Hits Log (conditional)
    all_rule_hits = []
    for r in results:
        if r.get("rule_hits"):
            for hit in r["rule_hits"]:
                all_rule_hits.append({"id": r["id"], "rule": hit["rule"], "input_fragment": hit["input_fragment"]})

    if all_rule_hits:
        rule_hits_log_path = output_base_dir / f"rule_hits_{today}.csv"
        with rule_hits_log_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["id", "rule", "input_fragment"])
            writer.writeheader()
            writer.writerows(all_rule_hits)

    # Calculate and Write Summary
    total = len(results); successes = sum(1 for r in results if r.get("success"))
    failures = total - successes; returns = sum(1 for r in results if "return" in r.get("tags", []))
    min_rule_hits = sum(1 for r in results if r.get("min_rule_applied"))
    avg_ratio = sum(_rate_value(r) for r in results) / total if total else 0
    throughput = total / elapsed_time if elapsed_time > 0 else 0
    
    rec_attempts = len(recovery_log) # recovery_log はリカバリー試行回数

    # 真のリカバリー成功数
    # recovered = True の行をカウント
    rec_successes = sum(1 for r in results if r.get("recovered")) 
    
    # min_rule_applied = True かつ recovered = False の行をカウント
    # これらの行は recover_failed_rows には渡されないため、recovered は False のまま
    rec_successes += sum(1 for r in results if r.get("min_rule_applied") and not r.get("recovered"))

    rec_rate = (rec_successes / rec_attempts * 100) if rec_attempts > 0 else 0
    min_rule_hit_rate = (min_rule_hits / total * 100) if total > 0 else 0

    summary_data = {
        "total": total, "success_rate": f"{successes/total*100:.2f}%" if total else "0.00%",
        "failure_rate": f"{failures/total*100:.2f}%" if total else "0.00%",
        "return_rate": f"{returns/total*100:.2f}%" if total else "0.00%",
        "avg_compression": f"{avg_ratio:.4f}", "throughput_rps": f"{throughput:.2f}",
        "recovery_attempts": rec_attempts, "recovery_successes": rec_successes,
        "recovery_success_rate": f"{rec_rate:.2f}%",
        "min_rule_hits": min_rule_hits,
        "min_rule_hit_rate": f"{min_rule_hit_rate:.2f}%"
    }

    if output_format in ["both", "csv"]:
        summary_file = output_base_dir / f"{mode}_{today}.summary.csv"
        with summary_file.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=summary_data.keys()); writer.writeheader(); writer.writerow(summary_data)
    
    if output_format in ["both", "md"]:
        # ここに Markdown 出力ロジックを追加する
        pass # 現時点では何もしない

    print("\n--- FINAL SUMMARY ---", file=sys.stderr)
    for key, value in summary_data.items(): print(f"{key}: {value}", file=sys.stderr)