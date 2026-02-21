import json

from pathlib import Path

from datetime import datetime, timezone

from typing import Dict, Any

from utils.slack_notifier import send_slack_message


script_dir = Path(__file__).resolve().parent

mini_logs_dir = script_dir / "mini_logs"

prev_status_file = mini_logs_dir / "mini_status_prev.json"


def load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except:
        return {}


def ensure_mini_status_file() -> None:
    """
    mini_status.json が存在しない場合、初期ファイルを生成する
    """
    mini_status_file = mini_logs_dir / "mini_status.json"
    if not mini_status_file.exists():
        mini_logs_dir.mkdir(parents=True, exist_ok=True)
        initial_data = {
            "status": "active",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "uptime": 0,
            "delay_sec": 0
        }
        mini_status_file.write_text(
            json.dumps(initial_data, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )
        print(f"[Mini Monitor] 初期ファイルを生成しました: {mini_status_file}")


def collect_mini_status() -> Dict[str, Any]:
    # ファイルが存在しない場合は初期化
    ensure_mini_status_file()
    
    status = {}
    for file in mini_logs_dir.glob("mini_status*.json"):
        data = load_json(file)
        if not data:
            continue

        mini_id = file.stem.replace("mini_status_", "")
        if not mini_id:
            mini_id = "mini_main"
        
        # timestamp と last_heartbeat を取得
        ts = data.get("last_heartbeat") or data.get("timestamp")
        if not ts:
            ts = None
        
        # delay_sec を Mini が書いた値を優先して使用
        delay_sec = data.get("delay_sec")
        if delay_sec is None:
            # delay_sec が無い場合は計算
            last_hb = None
            if ts:
                try:
                    last_hb = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                except:
                    last_hb = None
            
            if last_hb:
                now = datetime.now(timezone.utc)
                delay_sec = (now - last_hb).total_seconds()
            else:
                delay_sec = 0.0
        else:
            # delay_sec が存在する場合はそのまま使用
            delay_sec = float(delay_sec) if delay_sec is not None else 0.0
        
        # ステータス判定
        if delay_sec is None or delay_sec == 0.0:
            state = "unknown"
        elif delay_sec > 600:
            state = "stale"
        elif delay_sec > 60:
            state = "idle"
        else:
            state = "active"
        
        # uptime_seconds から uptime_hours を計算
        uptime_seconds = data.get("uptime_seconds") or data.get("uptime", 0)
        if not isinstance(uptime_seconds, (int, float)):
            uptime_seconds = 0
        uptime_hours = float(uptime_seconds) / 3600.0
        
        # すべてのフィールドを常に返す（欠損防止）
        status[mini_id] = {
            "status": state,
            "last_heartbeat": ts if ts else None,
            "delay_sec": round(delay_sec, 2),
            "uptime_seconds": int(uptime_seconds),
            "uptime_hours": round(uptime_hours, 2),
        }

    return status


def notify_mini_anomalies(current: Dict[str, Any]) -> None:
    prev = load_json(prev_status_file)
    stale_now = []
    recovered = []

    for mini_id, info in current.items():
        cur = info["status"]
        prv = prev.get(mini_id, {}).get("status")

        if cur == "stale" and prv != "stale":
            stale_now.append(mini_id)

        if prv == "stale" and cur == "active":
            recovered.append(mini_id)

    if stale_now:
        send_slack_message("*Mini異常検知*\n" + "\n".join(f"- {m}" for m in stale_now))

    if recovered:
        send_slack_message("*Mini回復*\n" + "\n".join(f"- {m}" for m in recovered))

    prev_status_file.write_text(json.dumps(current, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    cur = collect_mini_status()
    notify_mini_anomalies(cur)
    print(json.dumps(cur, indent=2, ensure_ascii=False))

