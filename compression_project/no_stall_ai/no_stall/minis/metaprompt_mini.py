"""
metaprompt_mini.py
メタプロンプトMini（監督・指示係） - 行動ログのチェックと最適化を担当

役割：
- 行動ログのチェック
- 次の一手の最適化
- 暴走防止
- タスクを正しい方向に誘導
"""

import json
import time
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from pathlib import Path
import requests
from ..mini_base import MiniBase

logger = logging.getLogger("metaprompt.mini")


class MetapromptMini(MiniBase):
    """
    メタプロンプトMini（監督・指示係）
    
    Miniネットワークの行動を監視し、最適化を提案する上位レイヤーMini。
    行動ログのチェック、次の一手の最適化、暴走防止、タスクの方向性誘導を行う。
    """
    
    # 行動ログの保存先
    ACTION_LOG_DIR = Path("logs/nostall/actions")
    # 異常検出のしきい値
    ANOMALY_THRESHOLDS = {
        "consecutive_failures": 5,
        "error_rate": 0.3,
        "execution_time_ms": 30000,  # 30秒
        "resource_usage_cpu": 90.0,
        "resource_usage_memory": 90.0,
    }
    
    def __init__(
        self,
        mini_id: Optional[str] = None,
        heartbeat_interval: int = 5,
        hub_api_url: Optional[str] = None,
        action_log_dir: Optional[Path] = None,
        task_port: Optional[int] = None,
    ):
        """
        メタプロンプトMiniの初期化
        
        Parameters
        ----------
        mini_id : str, optional
            既存のmini_idを指定。Noneの場合は自動生成
        heartbeat_interval : int
            心拍送信間隔（秒）
        hub_api_url : str, optional
            Hub APIのURL。Noneの場合はデフォルト値を使用
        action_log_dir : Path, optional
            行動ログの保存ディレクトリ
        task_port : int, optional
            タスクAPI用のポート番号。Noneの場合はデフォルト値（9001）を使用
        """
        super().__init__(
            mini_id=mini_id or "metaprompt_mini_001",
            capabilities=["heartbeat", "monitor", "task", "analyze", "optimize"],
            heartbeat_interval=heartbeat_interval,
            hub_api_url=hub_api_url,
            skill="supervision",
            task_port=task_port or 9001,  # デフォルト: 9001
        )
        
        self.action_log_dir = action_log_dir or self.ACTION_LOG_DIR
        self.action_log_dir.mkdir(parents=True, exist_ok=True)
        
        # 行動ログのキャッシュ
        self.action_logs: List[Dict[str, Any]] = []
        self.anomaly_history: List[Dict[str, Any]] = []
        
        self.logger.info(
            f"MetapromptMini initialized: mini_id={self.mini_id}, "
            f"action_log_dir={self.action_log_dir}"
        )
    
    def execute_task(self, task: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        タスクを実行
        
        Parameters
        ----------
        task : str
            タスク名（"check_actions", "optimize_next_step", "detect_anomaly", "prevent_runaway"など）
        params : Dict[str, Any]
            タスクパラメータ
        
        Returns
        -------
        Dict[str, Any]
            タスク実行結果
        """
        if task == "check_actions":
            return self._check_actions(params)
        elif task == "optimize_next_step":
            return self._optimize_next_step(params)
        elif task == "detect_anomaly":
            return self._detect_anomaly(params)
        elif task == "prevent_runaway":
            return self._prevent_runaway(params)
        elif task == "analyze_trend":
            return self._analyze_trend(params)
        elif task == "suggest_improvement":
            return self._suggest_improvement(params)
        else:
            return super().execute_task(task, params)
    
    def _check_actions(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        行動ログのチェック
        
        Parameters
        ----------
        params : Dict[str, Any]
            - mini_id: str (チェック対象のMini ID、省略時は全Mini)
            - time_range_minutes: int (チェックする時間範囲、デフォルト: 60)
            - check_type: str (チェックタイプ: "errors", "performance", "all")
        
        Returns
        -------
        Dict[str, Any]
            チェック結果
        """
        mini_id = params.get("mini_id")
        time_range_minutes = params.get("time_range_minutes", 60)
        check_type = params.get("check_type", "all")
        
        # 行動ログを読み込む
        action_logs = self._load_action_logs(mini_id, time_range_minutes)
        
        results = {
            "status": "ok",
            "checked_at": datetime.now().isoformat(),
            "time_range_minutes": time_range_minutes,
            "total_actions": len(action_logs),
            "checks": {}
        }
        
        if check_type in ["errors", "all"]:
            error_count = sum(1 for log in action_logs if log.get("status") == "error")
            results["checks"]["errors"] = {
                "count": error_count,
                "rate": error_count / len(action_logs) if action_logs else 0.0,
                "threshold": self.ANOMALY_THRESHOLDS["error_rate"]
            }
        
        if check_type in ["performance", "all"]:
            execution_times = [
                log.get("execution_time_ms", 0)
                for log in action_logs
                if "execution_time_ms" in log
            ]
            if execution_times:
                avg_time = sum(execution_times) / len(execution_times)
                max_time = max(execution_times)
                results["checks"]["performance"] = {
                    "avg_execution_time_ms": avg_time,
                    "max_execution_time_ms": max_time,
                    "threshold": self.ANOMALY_THRESHOLDS["execution_time_ms"]
                }
        
        return results
    
    def _optimize_next_step(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        次の一手の最適化
        
        Parameters
        ----------
        params : Dict[str, Any]
            - current_task: str (現在のタスク)
            - context: Dict[str, Any] (コンテキスト情報)
            - available_minis: List[str] (利用可能なMini IDのリスト)
        
        Returns
        -------
        Dict[str, Any]
            最適化提案
        """
        current_task = params.get("current_task", "")
        context = params.get("context", {})
        available_minis = params.get("available_minis", [])
        
        # Hub APIからMini情報を取得
        try:
            response = requests.get(
                f"{self.hub_api_url}/api/minis/list",
                timeout=5
            )
            response.raise_for_status()
            minis_data = response.json()
            
            if minis_data.get("status") != "ok":
                return {
                    "status": "error",
                    "message": "Failed to get mini list"
                }
            
            minis = minis_data.get("minis", {})
            
            # 最適なMiniを選択（スコアベース）
            best_mini = None
            best_score = -1.0
            
            for mini_id, mini_info in minis.items():
                if available_minis and mini_id not in available_minis:
                    continue
                
                # スコア計算（ELO、負荷、相性など）
                score = mini_info.get("score", 0.0)
                load_score = mini_info.get("load_score", 999.0)
                
                # 負荷が高い場合はスコアを下げる
                effective_score = score * (1.0 / (1.0 + load_score * 0.1))
                
                if effective_score > best_score:
                    best_score = effective_score
                    best_mini = mini_id
            
            if not best_mini:
                return {
                    "status": "error",
                    "message": "No suitable mini found"
                }
            
            # 最適化提案を生成
            suggestion = {
                "recommended_mini": best_mini,
                "reason": f"Highest effective score: {best_score:.2f}",
                "alternative_minis": [],
                "optimization_hints": []
            }
            
            # 代替案を提案
            sorted_minis = sorted(
                [(mid, minfo) for mid, minfo in minis.items() if mid != best_mini],
                key=lambda x: x[1].get("score", 0.0),
                reverse=True
            )[:3]
            
            suggestion["alternative_minis"] = [
                {
                    "mini_id": mid,
                    "score": minfo.get("score", 0.0),
                    "reason": "Alternative option"
                }
                for mid, minfo in sorted_minis
            ]
            
            return {
                "status": "ok",
                "suggestion": suggestion
            }
            
        except Exception as e:
            self.logger.error(f"Error optimizing next step: {e}")
            return {
                "status": "error",
                "message": str(e)
            }
    
    def _detect_anomaly(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        異常検出
        
        Parameters
        ----------
        params : Dict[str, Any]
            - mini_id: str (チェック対象のMini ID)
            - check_period_minutes: int (チェック期間、デフォルト: 10)
        
        Returns
        -------
        Dict[str, Any]
            異常検出結果
        """
        mini_id = params.get("mini_id")
        check_period_minutes = params.get("check_period_minutes", 10)
        
        if not mini_id:
            return {
                "status": "error",
                "message": "mini_id is required"
            }
        
        # 行動ログを読み込む
        action_logs = self._load_action_logs(mini_id, check_period_minutes)
        
        anomalies = []
        
        # 連続失敗チェック
        consecutive_failures = 0
        for log in reversed(action_logs):
            if log.get("status") == "error":
                consecutive_failures += 1
            else:
                break
        
        if consecutive_failures >= self.ANOMALY_THRESHOLDS["consecutive_failures"]:
            anomalies.append({
                "type": "consecutive_failures",
                "severity": "high",
                "value": consecutive_failures,
                "threshold": self.ANOMALY_THRESHOLDS["consecutive_failures"],
                "message": f"Mini '{mini_id}' has {consecutive_failures} consecutive failures"
            })
        
        # エラー率チェック
        if action_logs:
            error_count = sum(1 for log in action_logs if log.get("status") == "error")
            error_rate = error_count / len(action_logs)
            
            if error_rate >= self.ANOMALY_THRESHOLDS["error_rate"]:
                anomalies.append({
                    "type": "high_error_rate",
                    "severity": "medium",
                    "value": error_rate,
                    "threshold": self.ANOMALY_THRESHOLDS["error_rate"],
                    "message": f"Mini '{mini_id}' has error rate {error_rate:.2%}"
                })
        
        # 実行時間チェック
        execution_times = [
            log.get("execution_time_ms", 0)
            for log in action_logs
            if "execution_time_ms" in log
        ]
        if execution_times:
            max_time = max(execution_times)
            if max_time > self.ANOMALY_THRESHOLDS["execution_time_ms"]:
                anomalies.append({
                    "type": "slow_execution",
                    "severity": "medium",
                    "value": max_time,
                    "threshold": self.ANOMALY_THRESHOLDS["execution_time_ms"],
                    "message": f"Mini '{mini_id}' has slow execution: {max_time}ms"
                })
        
        # 異常を履歴に追加
        if anomalies:
            self.anomaly_history.append({
                "timestamp": datetime.now().isoformat(),
                "mini_id": mini_id,
                "anomalies": anomalies
            })
        
        return {
            "status": "ok",
            "mini_id": mini_id,
            "anomalies_detected": len(anomalies),
            "anomalies": anomalies
        }
    
    def _prevent_runaway(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        暴走防止
        
        Parameters
        ----------
        params : Dict[str, Any]
            - mini_id: str (チェック対象のMini ID)
            - task_chain: List[str] (タスクチェーン)
            - max_iterations: int (最大反復回数、デフォルト: 10)
        
        Returns
        -------
        Dict[str, Any]
            暴走防止結果
        """
        mini_id = params.get("mini_id")
        task_chain = params.get("task_chain", [])
        max_iterations = params.get("max_iterations", 10)
        
        # 同じタスクが繰り返されているかチェック
        if len(task_chain) > max_iterations:
            # タスクのパターンを分析
            recent_tasks = task_chain[-max_iterations:]
            unique_tasks = set(recent_tasks)
            
            if len(unique_tasks) <= 2:  # 2種類以下のタスクしかない
                return {
                    "status": "warning",
                    "action": "stop",
                    "message": f"Possible runaway detected: Mini '{mini_id}' is repeating tasks",
                    "recommendation": "Review task chain and consider resetting"
                }
        
        # リソース使用率チェック
        try:
            response = requests.get(
                f"{self.hub_api_url}/api/minis/list",
                timeout=5
            )
            response.raise_for_status()
            minis_data = response.json()
            
            if minis_data.get("status") == "ok":
                minis = minis_data.get("minis", {})
                if mini_id in minis:
                    mini_info = minis[mini_id]
                    cpu = mini_info.get("cpu", 0.0)
                    memory = mini_info.get("memory", 0.0)
                    
                    if cpu > self.ANOMALY_THRESHOLDS["resource_usage_cpu"]:
                        return {
                            "status": "warning",
                            "action": "throttle",
                            "message": f"High CPU usage detected: {cpu}%",
                            "recommendation": "Reduce task frequency"
                        }
                    
                    if memory > self.ANOMALY_THRESHOLDS["resource_usage_memory"]:
                        return {
                            "status": "warning",
                            "action": "throttle",
                            "message": f"High memory usage detected: {memory}%",
                            "recommendation": "Reduce task frequency"
                        }
        except Exception as e:
            self.logger.warning(f"Error checking resources: {e}")
        
        return {
            "status": "ok",
            "message": "No runaway detected"
        }
    
    def _analyze_trend(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        トレンド分析
        
        Parameters
        ----------
        params : Dict[str, Any]
            - mini_id: str (分析対象のMini ID)
            - period_hours: int (分析期間、デフォルト: 24)
        
        Returns
        -------
        Dict[str, Any]
            トレンド分析結果
        """
        mini_id = params.get("mini_id")
        period_hours = params.get("period_hours", 24)
        
        # 行動ログを読み込む
        action_logs = self._load_action_logs(mini_id, period_hours * 60)
        
        if not action_logs:
            return {
                "status": "ok",
                "message": "No data available for trend analysis",
                "trends": {}
            }
        
        # 時間帯ごとにグループ化
        hourly_stats = {}
        for log in action_logs:
            timestamp_str = log.get("timestamp", "")
            if timestamp_str:
                try:
                    timestamp = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
                    hour = timestamp.hour
                    
                    if hour not in hourly_stats:
                        hourly_stats[hour] = {
                            "total": 0,
                            "success": 0,
                            "error": 0,
                            "avg_time": 0.0
                        }
                    
                    hourly_stats[hour]["total"] += 1
                    if log.get("status") == "ok":
                        hourly_stats[hour]["success"] += 1
                    elif log.get("status") == "error":
                        hourly_stats[hour]["error"] += 1
                    
                    if "execution_time_ms" in log:
                        current_avg = hourly_stats[hour]["avg_time"]
                        count = hourly_stats[hour]["total"]
                        hourly_stats[hour]["avg_time"] = (
                            (current_avg * (count - 1) + log["execution_time_ms"]) / count
                        )
                except Exception:
                    pass
        
        return {
            "status": "ok",
            "mini_id": mini_id,
            "period_hours": period_hours,
            "trends": {
                "hourly_stats": hourly_stats,
                "total_actions": len(action_logs),
                "success_rate": sum(1 for log in action_logs if log.get("status") == "ok") / len(action_logs) if action_logs else 0.0
            }
        }
    
    def _suggest_improvement(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        改善提案
        
        Parameters
        ----------
        params : Dict[str, Any]
            - mini_id: str (提案対象のMini ID)
        
        Returns
        -------
        Dict[str, Any]
            改善提案
        """
        mini_id = params.get("mini_id")
        
        if not mini_id:
            return {
                "status": "error",
                "message": "mini_id is required"
            }
        
        # 異常検出を実行
        anomaly_result = self._detect_anomaly({"mini_id": mini_id})
        anomalies = anomaly_result.get("anomalies", [])
        
        suggestions = []
        
        for anomaly in anomalies:
            if anomaly["type"] == "consecutive_failures":
                suggestions.append({
                    "type": "restart",
                    "priority": "high",
                    "message": "Consider restarting the mini or checking for underlying issues",
                    "anomaly": anomaly
                })
            elif anomaly["type"] == "high_error_rate":
                suggestions.append({
                    "type": "review",
                    "priority": "medium",
                    "message": "Review task parameters and mini capabilities",
                    "anomaly": anomaly
                })
            elif anomaly["type"] == "slow_execution":
                suggestions.append({
                    "type": "optimize",
                    "priority": "medium",
                    "message": "Consider optimizing task execution or using a different mini",
                    "anomaly": anomaly
                })
        
        return {
            "status": "ok",
            "mini_id": mini_id,
            "suggestions": suggestions
        }
    
    def _load_action_logs(self, mini_id: Optional[str], time_range_minutes: int) -> List[Dict[str, Any]]:
        """
        行動ログを読み込む
        
        Parameters
        ----------
        mini_id : str, optional
            Mini ID（Noneの場合は全Mini）
        time_range_minutes : int
            時間範囲（分）
        
        Returns
        -------
        List[Dict[str, Any]]
            行動ログのリスト
        """
        # 実際の実装では、ログファイルから読み込む
        # ここでは簡易的な実装
        cutoff_time = datetime.now() - timedelta(minutes=time_range_minutes)
        
        filtered_logs = []
        for log in self.action_logs:
            timestamp_str = log.get("timestamp", "")
            if timestamp_str:
                try:
                    timestamp = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
                    if timestamp >= cutoff_time:
                        if not mini_id or log.get("mini_id") == mini_id:
                            filtered_logs.append(log)
                except Exception:
                    pass
        
        return filtered_logs


def main():
    """メタプロンプトMiniの起動"""
    metaprompt = MetapromptMini()
    metaprompt.run()


if __name__ == "__main__":
    main()

