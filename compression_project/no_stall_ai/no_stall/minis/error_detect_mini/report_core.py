"""
report_core.py
Auto-Heal週次レポート生成のコアロジック
"""
import json
import logging
from pathlib import Path
from datetime import datetime, timedelta
from collections import Counter
from typing import Dict, Any, List, Optional

logger = logging.getLogger("error_detect_mini")


def load_error_history(path: Path) -> List[Dict[str, Any]]:
    """
    エラー履歴ファイルを読み込む
    
    Args:
        path: error_history.jsonlのパス
    
    Returns:
        エラーイベントのリスト
    """
    if not path.exists():
        return []
    
    records = []
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    except Exception as e:
        logger.error(f"[ReportCore] Failed to load error history: {e}")
        return []
    
    return records


def generate_weekly_report(data: List[Dict[str, Any]], days: int = 7) -> Dict[str, Any]:
    """
    週次レポートを生成
    
    Args:
        data: エラーイベントのリスト
        days: 集計期間（日数）
    
    Returns:
        レポートデータの辞書
    """
    if not data:
        return {
            "period": f"過去{days}日間",
            "total_errors": 0,
            "success_rate": 0.0,
            "avg_time": 0.0,
            "top_errors": [],
            "summaries": [],
            "auto_heal_attempts": 0,
            "auto_heal_successes": 0,
            "error_types": {},
            "sources": {}
        }
    
    # 期間でフィルタ
    cutoff = datetime.now() - timedelta(days=days)
    recent = []
    for d in data:
        try:
            timestamp_str = d.get("timestamp", "")
            if timestamp_str:
                event_time = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
                if event_time.replace(tzinfo=None) >= cutoff:
                    recent.append(d)
        except Exception:
            continue
    
    if not recent:
        return {
            "period": f"過去{days}日間",
            "total_errors": 0,
            "success_rate": 0.0,
            "avg_time": 0.0,
            "top_errors": [],
            "summaries": [],
            "auto_heal_attempts": 0,
            "auto_heal_successes": 0,
            "error_types": {},
            "sources": {}
        }
    
    total = len(recent)
    
    # Auto-Heal統計
    auto_heal_attempts = sum(1 for d in recent if d.get("auto_heal_attempted", False))
    auto_heal_successes = sum(1 for d in recent if d.get("auto_heal_success", False))
    success_rate = round((auto_heal_successes / auto_heal_attempts * 100), 1) if auto_heal_attempts > 0 else 0.0
    
    # 平均修復時間（秒）
    latencies = []
    for d in recent:
        latency_ms = d.get("auto_heal_latency_ms")
        if latency_ms is not None:
            try:
                latencies.append(float(latency_ms) / 1000.0)  # ミリ秒を秒に変換
            except (ValueError, TypeError):
                pass
    
    avg_time = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
    
    # エラータイプ別集計
    error_types = Counter(d.get("error_type", "unknown") for d in recent)
    top_errors = error_types.most_common(5)
    
    # ソース別集計
    sources = Counter(d.get("source", "unknown") for d in recent)
    
    # ClarifyMini要約（最近の有効な要約）
    summaries = []
    for d in recent:
        meaning = d.get("clarified_meaning", "")
        if meaning and meaning not in ["ClarifyMini未接続", "ClarifyMini連携エラー"]:
            summaries.append(meaning)
    
    # 最近5件の要約
    recent_summaries = summaries[-5:] if len(summaries) > 5 else summaries
    
    # 期間文字列
    period_start = cutoff.strftime("%Y-%m-%d")
    period_end = datetime.now().strftime("%Y-%m-%d")
    
    return {
        "period": f"{period_start}〜{period_end}",
        "period_days": days,
        "total_errors": total,
        "auto_heal_attempts": auto_heal_attempts,
        "auto_heal_successes": auto_heal_successes,
        "success_rate": success_rate,
        "avg_time": avg_time,
        "top_errors": top_errors,
        "summaries": recent_summaries,
        "error_types": dict(error_types),
        "sources": dict(sources),
        "total_summaries": len(summaries)
    }


def generate_daily_report(data: List[Dict[str, Any]], date: Optional[str] = None) -> Dict[str, Any]:
    """
    日次レポートを生成
    
    Args:
        data: エラーイベントのリスト
        date: 日付文字列（YYYY-MM-DD形式）、Noneの場合は今日
    
    Returns:
        レポートデータの辞書
    """
    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")
    
    # 指定日のデータをフィルタ
    target_date = datetime.strptime(date, "%Y-%m-%d")
    next_date = target_date + timedelta(days=1)
    
    daily_data = []
    for d in data:
        try:
            timestamp_str = d.get("timestamp", "")
            if timestamp_str:
                event_time = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
                event_time_naive = event_time.replace(tzinfo=None)
                if target_date <= event_time_naive < next_date:
                    daily_data.append(d)
        except Exception:
            continue
    
    return generate_weekly_report(daily_data, days=1)

