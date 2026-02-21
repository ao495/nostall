# === flux_pro/reports/analyzer.py ===
# run_log.jsonl / recovery_log.jsonl を集計して CSV とグラフを出力
from pathlib import Path
import json
import csv
from datetime import datetime

LOGS_DIR = Path(__file__).resolve().parents[2] / "logs"
REPORTS_DIR = Path(__file__).resolve().parent
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

RUN_LOG = LOGS_DIR / "run_log.jsonl"
RECOVERY_LOG = LOGS_DIR / "recovery_log.jsonl"

OUT_SUMMARY_CSV = REPORTS_DIR / "summary_metrics.csv"
OUT_RECOVERY_CSV = REPORTS_DIR / "recovery_events.csv"
OUT_FIG_USAGE = REPORTS_DIR / "length_ratio_trend.png"
OUT_FIG_REC   = REPORTS_DIR / "recovery_trend.png"

def _load_jsonl(path: Path):
    rows = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                # 壊れた行は無視
                pass
    return rows

def _parse_ts(ts: str):
    try:
        return datetime.fromisoformat(ts.replace("Z",""))
    except Exception:
        return None

def collect_metrics():
    run_rows = _load_jsonl(RUN_LOG)
    print("DEBUG: loaded run_log entries =", len(run_rows))
    rec_rows = _load_jsonl(RECOVERY_LOG)
    


    # === 1) run_log 集計 ===
    timeline = []
    by_mode = {}

    for r in run_rows:
        # 柔軟に全形式対応
        mode = r.get("mode", "unknown")
        inp = int(r.get("input_length", 0) or 0)
        outp = int(
            r.get("compressed_length")
            or r.get("output_length")
            or 0
        )
        ratio = float(
            r.get("ratio")
            or ((outp / inp) if inp > 0 else 0.0)
        )
        ts = r.get("timestamp") or r.get("time") or None
        tsp = _parse_ts(ts) if ts else None

        # データが1件でもあれば記録
        if inp or outp or ratio:
            timeline.append({
                "ts": tsp,
                "mode": mode,
                "input": inp,
                "output": outp,
                "ratio": ratio
            })


        stat = by_mode.setdefault(mode, {
            "count": 0,
            "input_total": 0,
            "output_total": 0
        })
        stat["count"] += 1
        stat["input_total"] += inp
        stat["output_total"] += outp


    for mode, stat in by_mode.items():
        tot_in = stat["input_total"]
        tot_out = stat["output_total"]
        stat["avg_ratio"] = (tot_out / tot_in) if tot_in > 0 else 0.0

    # === 2) recovery_log 集計 ===
    # 各行: {"timestamp": "...", "status": "stall_detected|success|error|failed_all_retries", "info": {"attempt": int}}
    rec_timeline = []
    rec_stats = {"success":0, "stall_detected":0, "error":0, "failed_all_retries":0, "total_attempts":0}
    for r in rec_rows:
        status = r.get("status", "unknown")
        info = r.get("info", {}) or {}
        attempt = int(info.get("attempt", 0) or 0)
        ts = r.get("timestamp")
        tsp = _parse_ts(ts) if ts else None

        rec_timeline.append({"ts": tsp, "status": status, "attempt": attempt})
        if status in rec_stats:
            rec_stats[status] += 1
        rec_stats["total_attempts"] += 1 if attempt else 0

    # 成果まとめ
    summary = {
        "runs_total": sum(v["count"] for v in by_mode.values()) if by_mode else 0,
        "modes": by_mode,
        "recovery": rec_stats
    }
    
 # ▼ timelineから強制反映
    if timeline:
        summary["runs_total"] = len(timeline)
        if not by_mode and timeline:
            summary["modes"]["auto"] = {
                "count": len(timeline),
                "input_total": sum(r["input"] for r in timeline),
                "output_total": sum(r["output"] for r in timeline),
                "avg_ratio": sum(r["ratio"] for r in timeline) / len(timeline)
            }

    return summary, timeline, rec_timeline

     # ▼ ここを追加
    if not summary["runs_total"] and timeline:
        summary["runs_total"] = len(timeline)

    return summary, timeline, rec_timeline
    return summary, timeline, rec_timeline

def write_csv(summary, timeline, rec_timeline):
    # モード別サマリ
    with OUT_SUMMARY_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["mode", "runs", "total_input", "total_output", "avg_ratio"])
        for mode, stat in summary["modes"].items():
            w.writerow([mode, stat["count"], stat["input_total"], stat["output_total"], round(stat["avg_ratio"], 4)])

    # リカバリエベント
    with OUT_RECOVERY_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "status", "attempt"])
        for r in rec_timeline:
            w.writerow([r["ts"].isoformat() if r["ts"] else "", r["status"], r["attempt"]])

def try_plot(timeline, rec_timeline):
    # matplotlib が無い環境でも動くように try/except
    try:
        import matplotlib.pyplot as plt
    except Exception:
        return

    # === 図1: ratio の時系列（入力がある行のみ） ===
    xs, ys = [], []
    for i, r in enumerate(timeline):
        if r["input"] > 0:
            xs.append(i)
            ys.append(r["ratio"])
    if xs:
        plt.figure()
        plt.plot(xs, ys)
        plt.xlabel("Run index")
        plt.ylabel("Compression ratio (out/in)")
        plt.title("Flux Pro: Compression Ratio Trend")
        plt.savefig(OUT_FIG_USAGE)
        plt.close()

    # === 図2: リカバリ試行回数の時系列 ===
    if rec_timeline:
        xs2, ys2 = [], []
        for i, r in enumerate(rec_timeline):
            xs2.append(i)
            ys2.append(r.get("attempt", 0))
        plt.figure()
        plt.plot(xs2, ys2)
        plt.xlabel("Recovery event index")
        plt.ylabel("Attempt")
        plt.title("Flux Pro: Recovery Attempts Trend")
        plt.savefig(OUT_FIG_REC)
        plt.close()

def main():
    summary, timeline, rec_timeline = collect_metrics()
    write_csv(summary, timeline, rec_timeline)
    try_plot(timeline, rec_timeline)

    # 端末出力（要点だけ）
    modes = summary["modes"]
    rec = summary["recovery"]
    print("=== Flux Pro Report ===")
    print(f"Runs total : {summary['runs_total']}")
    if modes:
        for m, s in modes.items():
            print(f"- {m}: runs={s['count']}, avg_ratio={round(s['avg_ratio'],4)}")
    else:
        print("- no runs yet")
    print(f"Recovery   : success={rec.get('success',0)}, stall={rec.get('stall_detected',0)}, "
          f"errors={rec.get('error',0)}, failed={rec.get('failed_all_retries',0)}")
    print(f"[CSV] {OUT_SUMMARY_CSV.name}, {OUT_RECOVERY_CSV.name}")
    if OUT_FIG_USAGE.exists():
        print(f"[PNG] {OUT_FIG_USAGE.name}")
    if OUT_FIG_REC.exists():
        print(f"[PNG] {OUT_FIG_REC.name}")

if __name__ == "__main__":
    main()
