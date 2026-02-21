"""
analyzer_core.py
Recovery Analyzer Core - 復旧ログ解析エンジン

evolution_memory.jsonl を読み込んで、Mini の健康状態を分析する。
"""
from __future__ import annotations

import json
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional

# Recovery Log Store のインポート
try:
    from ...utils.recovery_log_store import get_action_stats
    RECOVERY_LOG_STORE_AVAILABLE = True
except ImportError:
    try:
        from no_stall_ai.no_stall.utils.recovery_log_store import get_action_stats
        RECOVERY_LOG_STORE_AVAILABLE = True
    except ImportError:
        RECOVERY_LOG_STORE_AVAILABLE = False

# Evolution Logger のインポート（既存のログパスを使用）
try:
    from ...utils.evolution_logger import load_events, LOG_PATH
    EVOLUTION_LOGGER_AVAILABLE = True
except ImportError:
    try:
        from no_stall_ai.no_stall.utils.evolution_logger import load_events, LOG_PATH
        EVOLUTION_LOGGER_AVAILABLE = True
    except ImportError:
        EVOLUTION_LOGGER_AVAILABLE = False
        # フォールバック: デフォルトパス
        LOG_PATH = Path("logs/dashboard/evolution_memory.jsonl")


class RecoveryAnalyzerCore:
    """
    復旧ログを解析して Mini の健康状態を評価する。
    
    主な機能:
    - 復旧イベントの集計
    - Mini 別の健康スコア計算
    - 悪化傾向の検出
    - 改善案の提案
    """
    
    def __init__(self, log_path: Optional[Path] = None):
        """
        Parameters
        ----------
        log_path : Optional[Path]
            ログファイルのパス（None の場合はデフォルトパス）
        """
        if log_path is None:
            self.log_path = LOG_PATH
        else:
            self.log_path = Path(log_path)
    
    def load_events(self, limit_hours: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        evolution_memory.jsonl からイベントを読み込む。
        
        Parameters
        ----------
        limit_hours : Optional[int]
            集計対象の時間範囲（時間単位）、None の場合は全期間
        
        Returns
        -------
        List[Dict[str, Any]]
            イベントのリスト
        """
        if EVOLUTION_LOGGER_AVAILABLE:
            return load_events(hours=limit_hours)
        
        # フォールバック: 直接読み込み
        if not self.log_path.exists():
            return []
        
        events = []
        now = datetime.now()
        cutoff = now - timedelta(hours=limit_hours) if limit_hours else None
        
        with self.log_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                    ts_str = ev.get("timestamp")
                    if not ts_str:
                        continue
                    ts = datetime.fromisoformat(ts_str)
                    if cutoff and ts < cutoff:
                        continue
                    events.append(ev)
                except Exception:
                    continue
        
        return events
    
    def summarize(self, hours: Optional[int] = None) -> Dict[str, Any]:
        """
        復旧イベントを集計する。
        
        Parameters
        ----------
        hours : Optional[int]
            集計対象の時間範囲（時間単位）、None の場合は全期間
        
        Returns
        -------
        Dict[str, Any]
            集計結果
        """
        events = self.load_events(limit_hours=hours)
        
        down = Counter()
        restart = Counter()
        port_fix = Counter()
        fin_fix = Counter()
        errors = Counter()
        
        # 時間別の集計（悪化傾向検出用）
        hourly_down = defaultdict(Counter)
        
        for ev in events:
            event_type = ev.get("event_type", "")
            src = ev.get("src", "")
            dst = ev.get("dst", "")
            
            # mini 名を取得
            mini = dst or ev.get("mini", "unknown")
            
            # タイムスタンプから時間を取得
            try:
                ts_str = ev.get("timestamp")
                if ts_str:
                    if isinstance(ts_str, str):
                        ts = datetime.fromisoformat(ts_str)
                    else:
                        ts = ts_str
                    hour_key = ts.strftime("%Y-%m-%d %H:00")
                else:
                    hour_key = None
            except Exception:
                hour_key = None
            
            if event_type == "mini_down":
                down[mini] += 1
                if hour_key:
                    hourly_down[hour_key][mini] += 1
            elif event_type == "mini_restart":
                restart[mini] += 1
            elif event_type == "port_cleanup":
                port_fix[mini] += 1
            elif event_type == "fin_wait_cleanup":
                fin_fix[src or "PortWatchCore"] += 1
            elif event_type and event_type.endswith("_error"):
                errors[mini] += 1
        
        return {
            "events_count": len(events),
            "mini_down": dict(down),
            "mini_restart": dict(restart),
            "port_cleanup": dict(port_fix),
            "fin_wait_cleanup": dict(fin_fix),
            "errors": dict(errors),
            "hourly_down": {k: dict(v) for k, v in hourly_down.items()},
        }
    
    def compute_health_scores(self, summary: Dict[str, Any]) -> Dict[str, float]:
        """
        Mini 別の健康スコアを計算する。
        
        スコア計算ロジック:
        - 基礎スコア: 100
        - ダウン1回: -5点
        - エラー1回: -10点
        - ダウンと再起動の不一致: -5点（再起動されなかった場合）
        
        Parameters
        ----------
        summary : Dict[str, Any]
            summarize() の結果
        
        Returns
        -------
        Dict[str, float]
            Mini 別の健康スコア（0-100）
        """
        scores: Dict[str, float] = {}
        
        all_minis = set(summary["mini_down"].keys()) | set(summary["mini_restart"].keys()) | set(summary["errors"].keys())
        
        for mini in all_minis:
            down_count = summary["mini_down"].get(mini, 0)
            restarts = summary["mini_restart"].get(mini, 0)
            errors = summary["errors"].get(mini, 0)
            
            # 基礎スコア 100 から、減点方式
            s = 100.0
            s -= down_count * 5.0
            s -= errors * 10.0
            s -= max(0, down_count - restarts) * 5.0  # 再起動されなかったダウン
            
            scores[mini] = max(0.0, round(s, 1))
        
        return scores
    
    def detect_degradation_trends(self, summary: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        悪化傾向を検出する。
        
        Parameters
        ----------
        summary : Dict[str, Any]
            summarize() の結果
        
        Returns
        -------
        List[Dict[str, Any]]
            悪化傾向のリスト
        """
        trends = []
        
        # 時間別のダウン数を分析
        hourly_down = summary.get("hourly_down", {})
        if not hourly_down:
            return trends
        
        # 各 Mini について、最近の時間帯でのダウン数が増加しているかチェック
        mini_hourly_counts: Dict[str, List[int]] = defaultdict(list)
        
        sorted_hours = sorted(hourly_down.keys())
        for hour_key in sorted_hours:
            for mini, count in hourly_down[hour_key].items():
                mini_hourly_counts[mini].append(count)
        
        # 最近3時間の平均と、その前3時間の平均を比較
        for mini, counts in mini_hourly_counts.items():
            if len(counts) < 6:
                continue
            
            recent_avg = sum(counts[-3:]) / 3.0
            previous_avg = sum(counts[-6:-3]) / 3.0 if len(counts) >= 6 else 0.0
            
            if recent_avg > previous_avg * 1.5 and recent_avg > 0:
                trends.append({
                    "mini": mini,
                    "type": "increasing_downtime",
                    "recent_avg": round(recent_avg, 2),
                    "previous_avg": round(previous_avg, 2),
                    "severity": "high" if recent_avg > 2.0 else "medium",
                })
        
        return trends
    
    def suggest_improvements(self, summary: Dict[str, Any], scores: Dict[str, float]) -> List[Dict[str, Any]]:
        """
        改善案を提案する。
        
        Parameters
        ----------
        summary : Dict[str, Any]
            summarize() の結果
        scores : Dict[str, float]
            compute_health_scores() の結果
        
        Returns
        -------
        List[Dict[str, Any]]
            改善案のリスト
        """
        suggestions = []
        
        for mini, score in scores.items():
            if score >= 80:
                continue  # 健康な Mini はスキップ
            
            down_count = summary["mini_down"].get(mini, 0)
            errors = summary["errors"].get(mini, 0)
            restarts = summary["mini_restart"].get(mini, 0)
            
            if down_count > restarts:
                suggestions.append({
                    "mini": mini,
                    "issue": "restart_failure",
                    "suggestion": f"{mini} が {down_count - restarts} 回再起動に失敗しています。起動コマンドを確認してください。",
                    "priority": "high",
                })
            
            if errors > down_count * 0.5:
                suggestions.append({
                    "mini": mini,
                    "issue": "high_error_rate",
                    "suggestion": f"{mini} のエラー率が高いです。ログを確認して根本原因を調査してください。",
                    "priority": "high",
                })
            
            if down_count > 5:
                suggestions.append({
                    "mini": mini,
                    "issue": "frequent_downtime",
                    "suggestion": f"{mini} が頻繁に落ちています。ポート競合やリソース不足の可能性があります。",
                    "priority": "medium",
                })
        
        return suggestions
    
    def recommend_action(
        self,
        mini: str,
        error_code: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        (mini, error_code) の組み合わせに対して、過去の経験から最適なアクションを推奨する。
        
        Parameters
        ----------
        mini : str
            Mini名（例: "ClarifyMini"）
        error_code : str
            エラーコード（例: "PortConflict", "ConnectionRefused"）
        context : Optional[Dict[str, Any]]
            追加コンテキスト（オプション）
        
        Returns
        -------
        Dict[str, Any]
            推奨結果
            {
                "action": str,  # 推奨アクションID
                "confidence": float,  # 信頼度 (0-1)
                "success_rate": float,  # 過去の成功率 (%)
                "total_tries": int,  # 過去の試行回数
                "alternatives": List[Dict],  # 代替アクション候補
                "reason": str  # 推奨理由
            }
        """
        if not RECOVERY_LOG_STORE_AVAILABLE:
            # recovery_log_storeが利用できない場合はデフォルトアクションを返す
            default_action = self._get_default_action(error_code)
            return {
                "action": default_action,
                "confidence": 0.5,
                "success_rate": 0.0,
                "total_tries": 0,
                "alternatives": [],
                "reason": "No historical data available, using default action"
            }
        
        # (mini, error_code) でフィルタしてアクション統計を取得
        stats = get_action_stats(mini=mini, error_code=error_code, limit=10)
        
        if not stats:
            # 該当するログがない場合は、error_codeのみで検索
            stats = get_action_stats(error_code=error_code, limit=10)
        
        if not stats:
            # それでも見つからない場合は、miniのみで検索
            stats = get_action_stats(mini=mini, limit=10)
        
        if not stats:
            # 完全にデータがない場合はデフォルトアクション
            default_action = self._get_default_action(error_code)
            return {
                "action": default_action,
                "confidence": 0.3,
                "success_rate": 0.0,
                "total_tries": 0,
                "alternatives": [],
                "reason": "No historical data found, using default action based on error_code"
            }
        
        # 最も成功率が高いアクションを選択
        best_action = stats[0]
        best_success_rate = best_action.get("success_rate", 0.0)
        best_total = best_action.get("total", 0)
        
        # 信頼度を計算（試行回数が多いほど信頼度が高い）
        # 試行回数10回以上で信頼度0.9以上、5回以上で0.7以上、それ以下で0.5以上
        if best_total >= 10:
            confidence = min(0.95, 0.7 + (best_success_rate / 100.0) * 0.25)
        elif best_total >= 5:
            confidence = min(0.8, 0.5 + (best_success_rate / 100.0) * 0.3)
        else:
            confidence = min(0.6, 0.3 + (best_success_rate / 100.0) * 0.3)
        
        # 代替アクション候補（成功率が70%以上のものを最大3つ）
        alternatives = [
            {
                "action": s["action"],
                "success_rate": s["success_rate"],
                "total": s["total"]
            }
            for s in stats[1:4]  # 2-4位まで
            if s.get("success_rate", 0.0) >= 70.0
        ]
        
        reason = (
            f"Based on {best_total} historical attempts, "
            f"{best_action['action']} has {best_success_rate:.1f}% success rate"
        )
        
        return {
            "action": best_action["action"],
            "confidence": round(confidence, 2),
            "success_rate": best_success_rate,
            "total_tries": best_total,
            "alternatives": alternatives,
            "reason": reason
        }
    
    def _get_default_action(self, error_code: str) -> str:
        """
        エラーコードからデフォルトアクションを決定
        
        Parameters
        ----------
        error_code : str
            エラーコード
        
        Returns
        -------
        str
            デフォルトアクションID
        """
        error_lower = error_code.lower()
        
        if "port" in error_lower or "10048" in error_code:
            return "kill_process_on_port"
        elif "connection" in error_lower or "refused" in error_lower or "10061" in error_code:
            return "restart_mini_service"
        elif "hub" in error_lower:
            return "restart_hub"
        elif "commander" in error_lower:
            return "restart_commander"
        else:
            # デフォルトは restart_mini_service
            return "restart_mini_service"

