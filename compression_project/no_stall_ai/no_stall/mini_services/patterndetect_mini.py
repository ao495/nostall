# no_stall/mini_services/patterndetect_mini.py

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from dataclasses import dataclass, asdict
from datetime import datetime, date, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


# ====== 共通ユーティリティ ======

ISO_FORMATS = [
    "%Y-%m-%dT%H:%M:%S.%fZ",
    "%Y-%m-%dT%H:%M:%S.%f",
    "%Y-%m-%dT%H:%M:%S",
]


def _parse_ts(value: Any) -> Optional[datetime]:
    """いろいろな形式のtimestampをdatetimeに変換（失敗時はNone）"""
    if value is None:
        return None

    if isinstance(value, datetime):
        return value

    if isinstance(value, (int, float)):
        # epoch秒として扱う
        try:
            return datetime.fromtimestamp(float(value))
        except Exception:
            return None

    if isinstance(value, str):
        # ISO風 or その他
        for fmt in ISO_FORMATS:
            try:
                return datetime.strptime(value, fmt)
            except Exception:
                continue
        # 最後の手段: fromisoformat
        try:
            return datetime.fromisoformat(value)
        except Exception:
            return None

    return None


# ====== タイムライン用データモデル ======

@dataclass
class TimelineEvent:
    ts: datetime
    category: str           # commands / navigation / errors / minis / db など
    source: str             # logger / powershell / python / mini_name 等
    payload: Dict[str, Any] # 元の行データそのまま突っ込む

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["ts"] = self.ts.isoformat()
        return d


# ====== PatternLoader 本体 ======

class PatternLoader:
    """
    LoggerMini が出力した JSONL / SQLite ログを読み込み、
    統合タイムラインを生成するローダー。

    想定ディレクトリ構成:
      base_dir/
        data/
          logs/
            commands/YYYYMMDD.jsonl
            navigation/YYYYMMDD.jsonl
            errors/YYYYMMDD.jsonl
            minis/YYYYMMDD.jsonl
          logger.db
    """

    def __init__(self, base_dir: Optional[Path] = None) -> None:
        if base_dir is None:
            # no_stall_ai/ を起点にする想定
            # このファイル: no_stall/mini_services/patterndetect_mini.py
            self.base_dir = Path(__file__).resolve().parents[2]
        else:
            self.base_dir = Path(base_dir).resolve()

        self.logs_dir = self.base_dir / "data" / "logs"
        self.db_path = self.base_dir / "data" / "logger.db"

    # --- 公開API ---

    def load_recent(self, n: int = 100) -> List[TimelineEvent]:
        """直近 n 件のイベント"""
        all_events = self._load_from_files_and_db()
        all_events.sort(key=lambda e: e.ts)
        if n <= 0:
            return all_events
        return all_events[-n:]

    def load_today(self) -> List[TimelineEvent]:
        """今日のイベントのみを返す"""
        today = date.today()
        # timezone-awareなdatetimeを作成
        tz = timezone.utc
        start = datetime.combine(today, datetime.min.time(), tzinfo=tz)
        end = datetime.combine(today, datetime.max.time(), tzinfo=tz)
        return self._load_between(start, end)

    def load_days(self, days: int = 7) -> List[TimelineEvent]:
        """直近 days 日分（デフォルト7日）のイベント"""
        end = datetime.now(timezone.utc)
        start = end - timedelta(days=days)
        return self._load_between(start, end)

    def load_all(self) -> List[TimelineEvent]:
        """ファイル＋DBを全部読み込んだ統合タイムライン"""
        events = self._load_from_files_and_db()
        events.sort(key=lambda e: e.ts)
        return events

    # --- 内部ロジック ---

    def _load_between(self, start: datetime, end: datetime) -> List[TimelineEvent]:
        events = self._load_from_files_and_db()
        # timezone-awareなdatetimeに統一して比較
        for e in events:
            if e.ts.tzinfo is None:
                # timezone-naiveな場合はUTCとして扱う
                e.ts = e.ts.replace(tzinfo=timezone.utc)
        events = [e for e in events if start <= e.ts <= end]
        events.sort(key=lambda e: e.ts)
        return events

    def _load_from_files_and_db(self) -> List[TimelineEvent]:
        events: List[TimelineEvent] = []

        # JSONLから読み込み
        events.extend(self._load_category_jsonl("commands"))
        events.extend(self._load_category_jsonl("navigation"))
        events.extend(self._load_category_jsonl("errors"))
        events.extend(self._load_category_jsonl("minis"))

        # SQLiteから読み込み（あれば）
        events.extend(self._load_from_db())

        # tsがNoneのものを落とす
        events = [e for e in events if isinstance(e.ts, datetime)]

        return events

    def _iter_jsonl_files(self, category: str) -> Iterable[Path]:
        """data/logs/<category>/YYYYMMDD.jsonl を列挙"""
        cat_dir = self.logs_dir / category
        if not cat_dir.exists():
            return []
        return sorted(cat_dir.glob("*.jsonl"))

    def _load_category_jsonl(self, category: str) -> List[TimelineEvent]:
        results: List[TimelineEvent] = []

        for path in self._iter_jsonl_files(category):
            try:
                with path.open("r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            row = json.loads(line)
                        except json.JSONDecodeError:
                            continue

                        ts_raw = (
                            row.get("ts")
                            or row.get("timestamp")
                            or row.get("time")
                            or row.get("ts_utc")
                        )
                        ts = _parse_ts(ts_raw)
                        if ts is None:
                            # ファイル名の日付から推測（ざっくり）
                            try:
                                date_str = path.stem  # 20251121 など
                                ts = datetime.strptime(date_str, "%Y%m%d")
                            except Exception:
                                continue

                        source = str(row.get("source") or row.get("origin") or category)

                        results.append(
                            TimelineEvent(
                                ts=ts,
                                category=category,
                                source=source,
                                payload=row,
                            )
                        )
            except FileNotFoundError:
                continue
            except Exception:
                # 1ファイル壊れてても全体は止めない
                continue

        return results

    def _load_from_db(self) -> List[TimelineEvent]:
        results: List[TimelineEvent] = []

        if not self.db_path.exists():
            return results

        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
        except Exception:
            return results

        try:
            cur = conn.cursor()
            # LoggerMiniの実装に合わせて調整
            # eventsテーブル: ts_utc, event_type, category, source, payload_json
            cur.execute(
                """
                SELECT
                    ts_utc,
                    event_type,
                    category,
                    source,
                    payload_json
                FROM events
                ORDER BY ts_utc ASC
                """
            )
            rows = cur.fetchall()
        except Exception:
            conn.close()
            return results

        for row in rows:
            try:
                ts = _parse_ts(row["ts_utc"])
                category = row["category"] or "db"
                source = row["source"] or "db"

                payload_raw = row["payload_json"]
                if isinstance(payload_raw, (str, bytes)):
                    try:
                        payload = json.loads(payload_raw)
                    except Exception:
                        payload = {"raw": payload_raw}
                elif isinstance(payload_raw, dict):
                    payload = payload_raw
                else:
                    payload = {"payload": payload_raw}

                if ts is None:
                    continue

                results.append(
                    TimelineEvent(
                        ts=ts,
                        category=category,
                        source=source,
                        payload=payload,
                    )
                )
            except Exception:
                continue

        conn.close()
        return results


# ============================================================
# STEP2: パターン抽出エンジン
# ============================================================

class PatternDetectEngine:
    """
    パターン抽出エンジン
    
    6つのパターン検知機能を統合：
    1. ループパターン検知
    2. ストレスポイント検知
    3. 行動パス抽出
    4. 異常パターン検知
    5. 時間帯パターン
    6. Mini依存パターン
    """
    
    def __init__(self, events: List[TimelineEvent]) -> None:
        """
        Parameters
        ----------
        events : List[TimelineEvent]
            タイムラインイベントのリスト
        """
        self.events = events
    
    # ---------------------------------------
    # ① ループパターン検知
    # ---------------------------------------
    def detect_loops(self) -> List[Dict[str, Any]]:
        """同じイベントが3回以上連続するパターンを検知"""
        loop_patterns: List[Dict[str, Any]] = []
        streak: List[str] = []
        
        for ev in self.events:
            key = f"{ev.category}::{ev.payload.get('event_type', 'unknown')}"
            if not streak:
                streak = [key]
            else:
                if streak[-1] == key:
                    streak.append(key)
                else:
                    if len(streak) >= 3:
                        loop_patterns.append({
                            "pattern": streak.copy(),
                            "count": len(streak),
                            "event_type": streak[0]
                        })
                    streak = [key]
        
        if len(streak) >= 3:
            loop_patterns.append({
                "pattern": streak,
                "count": len(streak),
                "event_type": streak[0]
            })
        
        return loop_patterns
    
    # ---------------------------------------
    # ② ストレスポイント検知
    # ---------------------------------------
    def detect_stress_points(self, window: int = 5) -> List[Dict[str, Any]]:
        """短時間にエラーやナビゲーションが集中するストレスポイントを検知"""
        stress_points: List[Dict[str, Any]] = []
        
        for i in range(len(self.events) - window + 1):
            cluster = self.events[i:i + window]
            error_count = sum(1 for ev in cluster if ev.category == "errors")
            nav_count = sum(1 for ev in cluster if ev.category == "navigation")
            
            if error_count >= 2 or nav_count >= 4:
                stress_points.append({
                    "start_ts": cluster[0].ts.isoformat(),
                    "end_ts": cluster[-1].ts.isoformat(),
                    "errors": error_count,
                    "navigation": nav_count,
                })
        
        return stress_points
    
    # ---------------------------------------
    # ③ 行動パス抽出（プレイリスト）
    # ---------------------------------------
    def build_behavior_path(self) -> List[str]:
        """イベントの時系列順の行動パスを生成"""
        return [
            f"{ev.category}::{ev.payload.get('event_type', 'unknown')}"
            for ev in self.events
        ]
    
    # ---------------------------------------
    # ④ 異常パターン検知
    # ---------------------------------------
    def detect_anomalies(self) -> List[Dict[str, Any]]:
        """稀なカテゴリや異常パターンを検知"""
        anomalies: List[Dict[str, Any]] = []
        categories = [ev.category for ev in self.events]
        count = Counter(categories)
        
        # 1回しか出現しないカテゴリを異常として検知
        for cat in count:
            if count[cat] == 1:
                anomalies.append({
                    "category": cat,
                    "message": "Rare category detected",
                    "count": 1
                })
        
        return anomalies
    
    # ---------------------------------------
    # ⑤ 時間帯パターン
    # ---------------------------------------
    def detect_time_patterns(self) -> Dict[int, int]:
        """時間帯ごとのイベント発生頻度を分析"""
        hours = [ev.ts.hour for ev in self.events]
        return dict(Counter(hours))
    
    # ---------------------------------------
    # ⑥ Mini依存パターン（Clarify→Commitなど）
    # ---------------------------------------
    def detect_mini_sequences(self) -> List[List[str]]:
        """Miniの連続実行パターンを検知"""
        sequences: List[List[str]] = []
        recent: List[str] = []
        
        for ev in self.events:
            src = ev.source
            if src.startswith("mini_") or "mini" in src.lower():
                recent.append(src)
            else:
                if len(recent) >= 2:
                    sequences.append(recent.copy())
                recent = []
        
        if len(recent) >= 2:
            sequences.append(recent)
        
        return sequences
    
    # ---------------------------------------
    # 総合実行
    # ---------------------------------------
    def extract_patterns(self) -> Dict[str, Any]:
        """全パターンを抽出して統合結果を返す"""
        return {
            "loop_patterns": self.detect_loops(),
            "stress_points": self.detect_stress_points(),
            "behavior_path": self.build_behavior_path(),
            "anomalies": self.detect_anomalies(),
            "time_patterns": self.detect_time_patterns(),
            "mini_sequences": self.detect_mini_sequences(),
        }


# ====== Miniクラスラッパ（他のMiniと同じインターフェース用） ======

class PatternDetectMini:
    """
    Commander / Miniネットワークから呼び出すためのラッパ。
    STEP1: タイムライン取得
    STEP2: パターン抽出エンジン統合
    """

    def __init__(self, base_dir: Optional[Path] = None) -> None:
        self.loader = PatternLoader(base_dir=base_dir)

    def analyze(self, n: int = 50) -> Dict[str, Any]:
        """
        STEP2: パターン抽出を実行
        STEP3-A1: 改善案ジェネレーター統合
        
        Parameters
        ----------
        n : int
            分析対象のイベント数（デフォルト: 50）
        
        Returns
        -------
        Dict[str, Any]
            パターン抽出結果 + 改善案
        """
        events = self.loader.load_recent(n)
        
        if not events:
            return {
                "summary": {
                    "total_events": 0,
                    "from": None,
                    "to": None,
                },
                "patterns": {
                    "loop_patterns": [],
                    "stress_points": [],
                    "behavior_path": [],
                    "anomalies": [],
                    "time_patterns": {},
                    "mini_sequences": [],
                },
                "suggestions": [],
                "events": [],
            }
        
        engine = PatternDetectEngine(events)
        patterns = engine.extract_patterns()
        
        # STEP3-A1: 改善案を生成
        suggestions = self.generate_suggestions(patterns)
        
        return {
            "summary": {
                "total_events": len(events),
                "from": events[0].ts.isoformat() if events else None,
                "to": events[-1].ts.isoformat() if events else None,
            },
            "patterns": patterns,
            "suggestions": suggestions,
            "events": [e.to_dict() for e in events],  # optional: raw timeline
        }

    # ============================================================
    # STEP3-A1: 改善案ジェネレーター（Suggestion Engine）
    # ============================================================
    def generate_suggestions(self, patterns: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        パターンから改善案を生成
        
        Parameters
        ----------
        patterns : Dict[str, Any]
            PatternDetectEngine.extract_patterns()の結果
        
        Returns
        -------
        List[Dict[str, Any]]
            改善案のリスト
        """
        suggestions: List[Dict[str, Any]] = []
        
        # ----------------------------------------
        # 1. Navigation集中 → Navigation最適化Mini
        # ----------------------------------------
        if patterns.get("stress_points"):
            suggestions.append({
                "type": "navigation_optimizer",
                "reason": "High navigation concentration detected",
                "detail": f"{len(patterns['stress_points'])} stress clusters found",
                "priority": "high"
            })
        
        # ----------------------------------------
        # 2. ループパターン → Clarify強化Mini
        # ----------------------------------------
        if patterns.get("loop_patterns"):
            suggestions.append({
                "type": "clarify_enhancer",
                "reason": "Loop behavior detected",
                "detail": f"{len(patterns['loop_patterns'])} loop sequences identified",
                "priority": "high"
            })
        
        # ----------------------------------------
        # 3. 異常カテゴリ → Error Watcher Mini
        # ----------------------------------------
        if patterns.get("anomalies"):
            anomaly_categories = [a.get("category", "unknown") for a in patterns["anomalies"]]
            suggestions.append({
                "type": "error_watcher",
                "reason": "Rare categories detected",
                "detail": f"Categories: {anomaly_categories}",
                "priority": "medium"
            })
        
        # ----------------------------------------
        # 4. Miniのシーケンス → セットプレイMini
        # ----------------------------------------
        if patterns.get("mini_sequences"):
            suggestions.append({
                "type": "sequence_optimizer",
                "reason": "Mini sequence detected",
                "detail": patterns["mini_sequences"],
                "priority": "medium"
            })
        
        # ----------------------------------------
        # 5. 時間帯偏り → タイミング最適化Mini
        # ----------------------------------------
        time_patterns = patterns.get("time_patterns", {})
        if time_patterns and len(time_patterns) == 1:
            hour = list(time_patterns.keys())[0]
            suggestions.append({
                "type": "timing_optimizer",
                "reason": "Events concentrated in one time slot",
                "detail": f"Most events occur at {hour:02d}:00",
                "priority": "low"
            })
        
        return suggestions

    def handle_task(self, task: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Commander / Dispatcher からのタスク入口想定。
        task:
          - "recent"
          - "today"
          - "days"
          - "all"
        """
        params = params or {}

        if task == "recent":
            n = int(params.get("n", 100))
            events = self.loader.load_recent(n=n)
        elif task == "today":
            events = self.loader.load_today()
        elif task == "days":
            days = int(params.get("days", 7))
            events = self.loader.load_days(days=days)
        elif task == "all":
            events = self.loader.load_all()
        else:
            return {
                "status": "error",
                "message": f"unknown task: {task}",
            }

        return {
            "status": "ok",
            "task": task,
            "count": len(events),
            "events": [e.to_dict() for e in events],
        }


# ====== 単体テスト用エントリポイント ======

def _print_summary(events: List[TimelineEvent], title: str) -> None:
    print("=" * 60)
    print(title)
    print(f"件数: {len(events)}")
    if not events:
        return
    print(f"最初: {events[0].ts.isoformat()} [{events[0].category}]")
    print(f"最後: {events[-1].ts.isoformat()} [{events[-1].category}]")
    print("- サンプル3件 -")
    for e in events[:3]:
        print(f"{e.ts.isoformat()} [{e.category}/{e.source}] {list(e.payload.keys())}")


if __name__ == "__main__":
    base = Path(__file__).resolve().parents[2]  # no_stall_ai 想定
    loader = PatternLoader(base_dir=base)

    recent = loader.load_recent(50)
    today = loader.load_today()
    week = loader.load_days(7)

    _print_summary(recent, "直近50件")
    _print_summary(today, "今日のイベント")
    _print_summary(week, "直近7日分")

