# === flux_pro/reports/analyzer_plus.py ===
# analyzer.py 拡張版：圧縮率・再送回数のしきい値アラート付き

from pathlib import Path
import json, csv
from datetime import datetime
import matplotlib.pyplot as plt

LOGS_DIR = Path(__file__).resolve().parents[2] / "logs"
OUT_DIR  = Path(__file__).resolve().parent
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ログファイルの正しいパス
RUN_LOGS = [
    Path("logs/run_log.jsonl"),
    Path("flux_pro/logs/no_stall_example.jsonl")  # ←必要なら
]
RECOVERY_LOG = LOGS_DIR / "recovery_log.jsonl"
OUT_SUMMARY_CSV = OUT_DIR / "summary_plus.csv"

# --- しきい値設定 ---
RATIO_ALERT = 0.8          # 圧縮率が0.8未満で警告
RETRY_ALERT = 2            # 再送試行が2回を超えたら警告

def _load_jsonl(p: Path):
    rows = []
    if p.exists():
        for line in p.open(encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows

def analyze():
    run_rows = []  # ← ここを追加
    for path in RUN_LOGS:
        if path.exists():
            run_rows.extend(_load_jsonl(path))


    rec_rows = _load_jsonl(RECOVERY_LOG)
    print(f"[DEBUG] runs={len(run_rows)}, recoveries={len(rec_rows)}")

    timeline = []
    for r in run_rows:
        mode = r.get("mode") or "legacy"
        ratio = r.get("ratio")
       
        if not ratio:
            inp = max(r.get("input_length", 1), 1)
            out = max(r.get("compressed_length", 1), 1)
            ratio = round(out / inp, 3)

    ts   = r.get("timestamp") or datetime.utcnow().isoformat()
    inp  = int(r.get("input_length", 0) or 0)
    outp = int(r.get("compressed_length", 0) or 0)

    ratio = (outp / inp) if inp else 0
    ts = r.get("timestamp") or datetime.utcnow().isoformat()
    timeline.append({"ts": ts, "mode": mode, "ratio": ratio})

    # === 平均計算 ===
    by_mode = {}
    for row in timeline:
        m = row["mode"]
        s = by_mode.setdefault(m, {"ratios": [], "alerts": 0})
        s["ratios"].append(row["ratio"])
        if row["ratio"] < RATIO_ALERT:
            s["alerts"] += 1

    # === 再送イベント ===
    for r in rec_rows:
        status = r.get("status")
        info = r.get("info", {}) or {}
        att = int(info.get("attempt", 0))
        if att > RETRY_ALERT:
            by_mode.setdefault("recovery", {"alerts": 0, "ratios": []})
            by_mode["recovery"]["alerts"] += 1

    # === CSV出力 ===
    with OUT_SUMMARY_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["mode", "avg_ratio", "alert_count", "samples"])
        for m, s in by_mode.items():
            avg = sum(s["ratios"]) / len(s["ratios"]) if s["ratios"] else 0
            w.writerow([m, round(avg, 3), s["alerts"], len(s["ratios"])])

    # === グラフ ===
    if timeline:
        plt.figure()
        xs = range(len(timeline))
        ys = [r["ratio"] for r in timeline]
        plt.plot(xs, ys, label="ratio")
        plt.axhline(RATIO_ALERT, color="r", linestyle="--", label="alert")
        plt.xlabel("Run index")
        plt.ylabel("Compression ratio")
        plt.title("Flux Pro Compression Trend (Analyzer Plus)")
        plt.legend()
        plt.savefig(OUT_DIR / "trend_plus.png")
        plt.close()

    print("=== Analyzer Plus Report ===")
    for m, s in by_mode.items():
        avg = sum(s["ratios"]) / len(s["ratios"]) if s["ratios"] else 0
        print(f"{m:10s} avg_ratio={avg:.3f} alerts={s['alerts']} samples={len(s['ratios'])}")
    print(f"[CSV] {OUT_SUMMARY_CSV.name}")
    print(f"[PNG] trend_plus.png")
        # しきい値超過なら通知
    if s["alerts"] > 0:
            msg = f"Mode {m} has {s['alerts']} alerts (avg_ratio={avg:.2f})"
            notify_local(msg)
            notify_slack(msg)


# === 通知機能追加 ===
import platform
import subprocess
import requests

# Slack Webhook URL（設定していない場合は空でOK）
SLACK_WEBHOOK_URL = ""  # 例: "https://hooks.slack.com/services/xxxx/yyyy/zzzz"

def notify_local(message: str):
    """Windows のトースト通知（PowerShell経由）"""
    if platform.system() == "Windows":
        try:
            ps_script = f'''
            [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
            $template = [Windows.UI.Notifications.ToastTemplateType]::ToastText02
            $xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent($template)
            $textNodes = $xml.GetElementsByTagName("text")
            $textNodes.Item(0).AppendChild($xml.CreateTextNode("Flux Pro Alert")) | Out-Null
            $textNodes.Item(1).AppendChild($xml.CreateTextNode("{message}")) | Out-Null
            $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
            [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("Flux Pro").Show($toast)
            '''
            subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", ps_script], check=False)
        except Exception:
            pass
    else:
        print(f"[ALERT] {message}")

def notify_slack(message: str):
    """Slack通知（Webhook利用）"""
    if not SLACK_WEBHOOK_URL:
        return
    try:
        requests.post(SLACK_WEBHOOK_URL, json={"text": f":warning: *Flux Pro Alert*\n{message}"}, timeout=3)
    except Exception:
        pass


if __name__ == "__main__":
    analyze()
