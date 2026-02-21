# no_stall_ai/no_stall/mini_services/log_curator_mini.py
"""
Log Curator Mini
クラスタのイベントログ・メモリを集計・分析するMiniサービス
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional

from fastapi import FastAPI, HTTPException, Query

BASE_DIR = Path(__file__).resolve().parents[3]  # compression_project ルート想定
NOSTALL_DIR = BASE_DIR / ".nostall"
EVENTS_DIR = NOSTALL_DIR / "events"
MEMORY_DIR = NOSTALL_DIR / "memory"
OUTPUT_DIR = NOSTALL_DIR / "log_curator"

EVENTS_DIR.mkdir(parents=True, exist_ok=True)
MEMORY_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

EVENTS_FILE = EVENTS_DIR / "cluster_events.jsonl"
MINI_STATS_FILE = MEMORY_DIR / "mini_stats.json"
USAGE_FILE = MEMORY_DIR / "usage_history.json"

SUMMARY_JSON = OUTPUT_DIR / "summary_latest.json"
SUMMARY_MD = OUTPUT_DIR / "summary_latest.md"

app = FastAPI(title="NoStall Log Curator Mini", version="0.1.0")


# ─────────────────────────────
# 基本ユーティリティ
# ─────────────────────────────

def _load_json(path: Path, default):
    """JSONファイルを読み込む"""
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _iter_jsonl(path: Path):
    """JSONLファイルを行ごとに読み込む"""
    if not path.exists():
        return
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except Exception:
                continue


def _parse_ts(ts_str: str) -> Optional[datetime]:
    """タイムスタンプ文字列をdatetimeに変換"""
    if not ts_str:
        return None
    try:
        return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
    except Exception:
        return None


# ─────────────────────────────
# 集計ロジック
# ─────────────────────────────

def build_summary(days: int = 7) -> Dict[str, Any]:
    """過去 N 日のログとメモリを集計してサマリーを構築"""
    now = datetime.utcnow()
    since = now - timedelta(days=days)

    # イベント集計
    event_type_counter = Counter()
    role_counter = Counter()
    mini_error_counter = Counter()
    mini_restart_counter = Counter()
    last_event_ts: Dict[str, datetime] = {}
    daily_events = Counter()

    for ev in _iter_jsonl(EVENTS_FILE):
        ts = _parse_ts(ev.get("timestamp") or ev.get("time") or "")
        if ts is None or ts < since:
            continue

        etype = ev.get("event_type") or ev.get("event") or ev.get("type") or "unknown"
        event_type_counter[etype] += 1

        mini_id = ev.get("mini_id")
        role = ev.get("role")
        action = ev.get("action", "")

        if role:
            role_counter[role] += 1
        if etype in ("error", "repair_error", "repair_failed") and mini_id:
            mini_error_counter[mini_id] += 1
        if (etype in ("repair", "evolution", "spawn") or action in ("restart", "spawn")) and mini_id:
            mini_restart_counter[mini_id] += 1

        if ts:
            last_event_ts[etype] = max(last_event_ts.get(etype, ts), ts)
            day_key = ts.strftime("%Y-%m-%d")
            daily_events[day_key] += 1

    # Mini stats (エラー・遅延など)
    mini_stats = _load_json(MINI_STATS_FILE, {})
    mini_summary: Dict[str, Any] = {}
    for mini_id, meta in mini_stats.items():
        role = meta.get("role")
        errors = meta.get("errors", 0)
        latency = meta.get("latency_avg")
        usage = meta.get("usage", None)
        last_seen = meta.get("last_seen")

        mini_summary[mini_id] = {
            "role": role,
            "errors": errors,
            "latency_avg": latency,
            "usage": usage,
            "last_seen": last_seen,
        }

    # usage history は件数ベースで簡易統計
    usage_logs = _load_json(USAGE_FILE, [])
    usage_counter = Counter()
    for u in usage_logs:
        ev = u.get("event") or "unknown"
        usage_counter[ev] += 1

    summary: Dict[str, Any] = {
        "range_days": days,
        "generated_at": now.isoformat(),
        "events": {
            "total": sum(event_type_counter.values()),
            "by_type": dict(event_type_counter),
            "by_role": dict(role_counter),
            "daily_counts": dict(daily_events),
        },
        "minis": {
            "count": len(mini_summary),
            "errors_by_mini": dict(mini_error_counter),
            "restarts_by_mini": dict(mini_restart_counter),
            "stats": mini_summary,
        },
        "usage": {
            "total_records": len(usage_logs),
            "by_event": dict(usage_counter),
        },
    }

    # 保存しておく（JSON + Markdown）
    SUMMARY_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    SUMMARY_MD.write_text(render_summary_markdown(summary), encoding="utf-8")

    return summary


def render_summary_markdown(summary: Dict[str, Any]) -> str:
    """Markdown レポート生成"""
    lines: List[str] = []
    lines.append("# NoStall Log Summary")
    lines.append("")
    lines.append(f"- Range: last {summary.get('range_days')} days")
    lines.append(f"- Generated at: {summary.get('generated_at')}")
    lines.append("")

    ev = summary.get("events", {})
    lines.append("## Events")
    lines.append(f"- Total events: {ev.get('total', 0)}")
    lines.append("")

    lines.append("### Events by type")
    for k, v in sorted((ev.get("by_type") or {}).items(), key=lambda x: x[1], reverse=True):
        lines.append(f"- {k}: {v}")
    lines.append("")

    lines.append("### Events by role")
    for k, v in sorted((ev.get("by_role") or {}).items(), key=lambda x: x[1], reverse=True):
        lines.append(f"- {k}: {v}")
    lines.append("")

    minis = summary.get("minis", {})
    lines.append("## Minis")
    lines.append(f"- Total minis: {minis.get('count', 0)}")
    lines.append("")

    errors_by_mini = minis.get("errors_by_mini") or {}
    if errors_by_mini:
        lines.append("### Error counts")
        for k, v in sorted(errors_by_mini.items(), key=lambda x: x[1], reverse=True):
            lines.append(f"- {k}: {v}")
        lines.append("")

    restarts_by_mini = minis.get("restarts_by_mini") or {}
    if restarts_by_mini:
        lines.append("### Restart counts")
        for k, v in sorted(restarts_by_mini.items(), key=lambda x: x[1], reverse=True):
            lines.append(f"- {k}: {v}")
        lines.append("")

    usage = summary.get("usage", {})
    lines.append("## Usage")
    lines.append(f"- Total usage records: {usage.get('total_records', 0)}")
    lines.append("")

    usage_by_event = usage.get("by_event") or {}
    if usage_by_event:
        lines.append("### Usage by event")
        for k, v in sorted(usage_by_event.items(), key=lambda x: x[1], reverse=True):
            lines.append(f"- {k}: {v}")
        lines.append("")

    return "\n".join(lines)


def cleanup_old_events(keep_days: int = 30) -> int:
    """古いイベントを削除して events.jsonl をクリーンアップ"""
    if not EVENTS_FILE.exists():
        return 0

    now = datetime.utcnow()
    since = now - timedelta(days=keep_days)

    kept: List[str] = []
    removed = 0

    with EVENTS_FILE.open("r", encoding="utf-8") as f:
        for line in f:
            line_stripped = line.strip()
            if not line_stripped:
                continue
            try:
                obj = json.loads(line_stripped)
            except Exception:
                # 壊れた行は削除扱い
                removed += 1
                continue

            ts = _parse_ts(obj.get("timestamp") or obj.get("time") or "")
            if ts is None or ts < since:
                removed += 1
                continue

            kept.append(line_stripped + "\n")

    EVENTS_FILE.write_text("".join(kept), encoding="utf-8")
    return removed


# ─────────────────────────────
# API エンドポイント
# ─────────────────────────────

@app.get("/health")
def health():
    """ヘルスチェック"""
    return {
        "status": "ok",
        "events_file_exists": EVENTS_FILE.exists(),
        "mini_stats_exists": MINI_STATS_FILE.exists(),
        "usage_file_exists": USAGE_FILE.exists(),
    }


@app.get("/summary")
def get_summary(days: int = Query(7, ge=1, le=90)):
    """過去 N 日のイベント・メモリを集計したサマリーを返す"""
    summary = build_summary(days=days)
    return {"status": "ok", "summary": summary}


@app.get("/trend")
def get_trend(days: int = Query(14, ge=1, le=180)):
    """日別イベント件数のトレンドだけを返す軽量API"""
    now = datetime.utcnow()
    since = now - timedelta(days=days)
    daily = Counter()

    for ev in _iter_jsonl(EVENTS_FILE):
        ts = _parse_ts(ev.get("timestamp") or ev.get("time") or "")
        if ts is None or ts < since:
            continue
        day_key = ts.strftime("%Y-%m-%d")
        daily[day_key] += 1

    return {
        "status": "ok",
        "days": days,
        "daily_counts": dict(sorted(daily.items())),
    }


@app.post("/cleanup")
def post_cleanup(keep_days: int = Query(30, ge=1, le=365)):
    """古いイベントログを削除して events.jsonl を軽量化"""
    removed = cleanup_old_events(keep_days=keep_days)
    return {
        "status": "ok",
        "removed": removed,
        "keep_days": keep_days,
    }


@app.get("/raw/events")
def get_raw_events(limit: int = Query(100, ge=1, le=1000)):
    """最新のイベントをそのまま返すデバッグ用途"""
    if not EVENTS_FILE.exists():
        return {"status": "ok", "events": []}

    rows: List[Dict[str, Any]] = []
    # 末尾から読みたいので一旦全部読む（件数制限付きなので妥協）
    all_lines = list(_iter_jsonl(EVENTS_FILE))
    for obj in reversed(all_lines[-limit:]):
        rows.append(obj)
    return {"status": "ok", "count": len(rows), "events": rows}

