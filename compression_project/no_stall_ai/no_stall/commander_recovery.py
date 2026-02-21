"""
commander_recovery.py
NoStall Commander Recovery System - 完全自動復旧ループ

Commander が Mini の死活を監視し、自動復旧を実行する。
PortWatchMini と連携して FIN_WAIT_2 / CLOSE_WAIT も自動修復。
"""
from __future__ import annotations

import json
import time
import subprocess
import sys
import logging
from pathlib import Path
from typing import Dict, Any, Optional

import requests

# ロガー設定（早期初期化）
logger = logging.getLogger("commander_recovery")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)

# Evolution Logger のインポート
try:
    from .utils.evolution_logger import log_event
    EVOLUTION_LOGGER_AVAILABLE = True
except ImportError:
    try:
        from no_stall_ai.no_stall.utils.evolution_logger import log_event
        EVOLUTION_LOGGER_AVAILABLE = True
    except ImportError:
        EVOLUTION_LOGGER_AVAILABLE = False
        logger.warning("[CommanderRecovery] evolution_logger not available, recovery events will not be logged")

# AI Advisor のインポート
try:
    from .commander_ai_advisor import CommanderAIAdvisor, ActionPlan
    AI_ADVISOR_AVAILABLE = True
except ImportError:
    try:
        from no_stall_ai.no_stall.commander_ai_advisor import CommanderAIAdvisor, ActionPlan
        AI_ADVISOR_AVAILABLE = True
    except ImportError:
        AI_ADVISOR_AVAILABLE = False
        logger.warning("[CommanderRecovery] AI advisor not available, using rule-based decisions")


class CommanderRecovery:
    """
    Commander の自動復旧システム。
    
    Mini の死活を監視し、落ちた Mini を自動で復旧させる。
    PortWatchMini と連携してポート問題も自動修復。
    """
    
    def __init__(
        self,
        config: Dict[str, Dict[str, Any]],
        portwatch_url: str = "http://127.0.0.1:8490",
        analyzer_url: str = "http://127.0.0.1:8330",
        check_interval: int = 5,
        analyzer_poll_interval: int = 60,
        alert_threshold: float = 60.0,
        panic_threshold: float = 40.0,
        policy_path: Optional[str] = None,
    ):
        """
        Parameters
        ----------
        config : Dict[str, Dict[str, Any]]
            Mini の設定辞書
            {
                "MiniName": {
                    "port": int,
                    "start_cmd": str
                }
            }
        portwatch_url : str
            PortWatchMini の URL
        analyzer_url : str
            RecoveryAnalyzerMini の URL
        check_interval : int
            チェック間隔（秒）
        analyzer_poll_interval : int
            AI ナースへのポーリング間隔（秒）
        alert_threshold : float
            重点監視モード開始の健康スコア閾値（デフォルト、ポリシーで上書き可能）
        panic_threshold : float
            緊急処置モード開始の健康スコア閾値（デフォルト、ポリシーで上書き可能）
        policy_path : Optional[str]
            ポリシーファイルのパス（None の場合はデフォルトパス）
        """
        self.config = config
        self.portwatch_url = portwatch_url
        self.analyzer_url = analyzer_url
        
        # ポリシーを読み込む
        self.policy = load_policy(policy_path)
        
        # ポリシーから設定を取得（なければデフォルト値を使用）
        global_policy = self.policy.get("global", {})
        
        self.check_interval = global_policy.get("check_interval", check_interval)
        self.analyzer_poll_interval = global_policy.get("analyzer_poll_interval", analyzer_poll_interval)
        self.alert_threshold = global_policy.get("alert_threshold", alert_threshold)
        self.panic_threshold = global_policy.get("panic_threshold", panic_threshold)
        
        # 時間帯別設定
        self.time_based_policy = self.policy.get("time_based", {})
        self.port_cleanup_policy = self.policy.get("port_cleanup", {})
        self.post_restart_policy = self.policy.get("post_restart", {})
        self.running = False
        self.recovery_history: list = []
        
        # 重点監視モード管理
        self.intensive_monitoring: Dict[str, bool] = {}
        self.health_scores: Dict[str, float] = {}
        self.last_analyzer_poll: float = 0.0
        self.analyzer_data: Optional[Dict[str, Any]] = None
        
        # 予兆検知・事前処置管理
        self.last_restart_time: Dict[str, float] = {}  # Mini 別の最終再起動時刻
        self.restart_error_count: Dict[str, int] = {}  # 再起動直後のエラー回数
        self.preventive_restart_cooldown: Dict[str, float] = {}  # 事前再起動のクールダウン
        self.hourly_port_issues: Dict[int, int] = {}  # 時間帯別のポート障害数
        
        # AI アドバイザー
        self.ai_advisor: Optional[CommanderAIAdvisor] = None
        if AI_ADVISOR_AVAILABLE:
            self.ai_advisor = CommanderAIAdvisor(policy=self.policy)
            logger.info("[CommanderRecovery] AI Advisor enabled")
        else:
            logger.info("[CommanderRecovery] AI Advisor disabled, using rule-based decisions")
    
    def get_mini_policy(self, mini_name: str) -> Dict[str, Any]:
        """
        Mini 固有のポリシーを取得（グローバル設定とマージ）。
        
        Parameters
        ----------
        mini_name : str
            Mini の名前
        
        Returns
        -------
        Dict[str, Any]
            Mini 固有のポリシー設定
        """
        global_policy = self.policy.get("global", {})
        mini_policy = self.policy.get("mini_specific", {}).get(mini_name, {})
        
        # グローバル設定をベースに、Mini固有設定で上書き
        result = global_policy.copy()
        result.update(mini_policy)
        
        return result
    
    def get_time_based_settings(self) -> Dict[str, Any]:
        """
        現在の時間帯に応じた設定を取得。
        
        Returns
        -------
        Dict[str, Any]
            時間帯別設定
        """
        from datetime import datetime
        current_hour = datetime.now().hour
        
        aggressive_hours = self.time_based_policy.get("aggressive_mode_hours", [])
        normal_hours = self.time_based_policy.get("normal_mode_hours", [])
        
        if current_hour in aggressive_hours:
            return self.time_based_policy.get("aggressive_mode_settings", {})
        elif current_hour in normal_hours:
            return self.time_based_policy.get("normal_mode_settings", {})
        else:
            # デフォルト設定
            return {
                "check_interval": self.check_interval,
                "proactive_cleanup_rate": 0.1,
                "preventive_restart_aggressive": False,
            }
    
    def _log(self, mini_name: str, event_type: str, detail: Dict[str, Any]) -> None:
        """
        復旧イベントを evolution_logger に記録。
        
        Parameters
        ----------
        mini_name : str
            Mini の名前
        event_type : str
            イベント種別（"mini_down", "mini_restart", "port_cleanup" など）
        detail : Dict[str, Any]
            イベントの詳細情報
        """
        if not EVOLUTION_LOGGER_AVAILABLE:
            return
        
        try:
            log_event(
                event_type=event_type,
                src="CommanderRecovery",
                dst=mini_name,
                meta={
                    "mini": mini_name,
                    **detail
                }
            )
        except Exception as e:
            logger.warning(f"[CommanderRecovery] Failed to log event: {e}")
        
    def is_alive(self, port: int) -> bool:
        """
        Mini が生きているかチェック（/health エンドポイント）。
        
        Parameters
        ----------
        port : int
            チェックするポート番号
        
        Returns
        -------
        bool
            生きている場合 True
        """
        try:
            r = requests.get(f"http://127.0.0.1:{port}/health", timeout=1)
            return r.status_code == 200
        except Exception:
            return False
    
    def cleanup_port(self, mini_name: str, port: int) -> Optional[Dict[str, Any]]:
        """
        PortWatchMini にポート修復を依頼（FIN_WAIT_2 / CLOSE_WAIT 自動修復）。
        
        Parameters
        ----------
        mini_name : str
            Mini の名前（ログ記録用）
        port : int
            修復するポート番号
        
        Returns
        -------
        Optional[Dict[str, Any]]
            修復結果（失敗時は None）
        """
        url = f"{self.portwatch_url}/ports/cleanup_fin_wait"
        data = {"ports": [port], "dry_run": False}
        
        try:
            logger.info(f"[Commander] Port cleanup: {port}")
            r = requests.post(url, json=data, timeout=10)
            r.raise_for_status()
            result = r.json()
            
            # ログを記録
            if "result" in result and "logs" in result["result"]:
                for log_msg in result["result"]["logs"]:
                    logger.info(f"[PortWatch] {log_msg}")
            
            # 進化ログに記録
            self._log(
                mini_name,
                "port_cleanup",
                {
                    "port": port,
                    "result": result.get("result", {}),
                },
            )
            
            return result
        except Exception as e:
            logger.warning(f"[Commander] Port cleanup failed: {e}")
            
            # エラーも進化ログに記録
            self._log(
                mini_name,
                "port_cleanup_error",
                {"port": port, "error": str(e)},
            )
            
            return None
    
    def restart_mini(self, mini_name: str, cfg: Dict[str, Any]) -> bool:
        """
        Mini を再起動。
        
        Parameters
        ----------
        mini_name : str
            Mini の名前
        cfg : Dict[str, Any]
            Mini の設定（port, start_cmd）
        
        Returns
        -------
        bool
            再起動成功時 True
        """
        cmd = cfg["start_cmd"]
        logger.info(f"[Commander] Restarting {mini_name}: {cmd}")
        
        try:
            # Windows と Unix で異なる起動方法
            if sys.platform == "win32":
                creation_flags = subprocess.CREATE_NEW_CONSOLE
                subprocess.Popen(
                    cmd,
                    shell=True,
                    creationflags=creation_flags
                )
            else:
                subprocess.Popen(
                    cmd,
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
            
            # 再起動履歴を記録
            self.recovery_history.append({
                "mini_name": mini_name,
                "timestamp": time.time(),
                "port": cfg["port"],
            })
            
            # 進化ログに記録
            self._log(
                mini_name,
                "mini_restart",
                {"command": cmd, "status": "launched", "port": cfg["port"]},
            )
            
            return True
        except Exception as e:
            logger.error(f"[Commander] Restart failed: {e}")
            
            # エラーも進化ログに記録
            self._log(
                mini_name,
                "mini_restart_error",
                {"command": cmd, "error": str(e), "port": cfg["port"]},
            )
            
            return False
    
    def poll_analyzer(self) -> Optional[Dict[str, Any]]:
        """
        RecoveryAnalyzerMini から健康状態を取得する。
        
        Returns
        -------
        Optional[Dict[str, Any]]
            解析結果（失敗時は None）
        """
        try:
            url = f"{self.analyzer_url}/analyzer/summary"
            r = requests.get(url, timeout=5)
            r.raise_for_status()
            result = r.json()
            
            if result.get("status") == "ok":
                self.analyzer_data = result
                # 健康スコアを更新
                health_scores = result.get("health_scores", {})
                self.health_scores.update(health_scores)
                
                # 重点監視モードを更新
                for mini_name, score in health_scores.items():
                    if score < self.alert_threshold:
                        if not self.intensive_monitoring.get(mini_name, False):
                            logger.info(f"[Commander] 🚨 {mini_name} entered intensive monitoring mode (score: {score:.1f})")
                            self._log(
                                mini_name,
                                "intensive_monitoring_started",
                                {"health_score": score, "threshold": self.alert_threshold},
                            )
                        self.intensive_monitoring[mini_name] = True
                    else:
                        if self.intensive_monitoring.get(mini_name, False):
                            logger.info(f"[Commander] ✅ {mini_name} exited intensive monitoring mode (score: {score:.1f})")
                            self._log(
                                mini_name,
                                "intensive_monitoring_ended",
                                {"health_score": score},
                            )
                        self.intensive_monitoring[mini_name] = False
                
                return result
            else:
                logger.warning(f"[Commander] Analyzer returned error: {result.get('error')}")
                return None
        except Exception as e:
            logger.debug(f"[Commander] Analyzer poll failed: {e}")
            return None
    
    def get_check_interval(self, mini_name: str) -> int:
        """
        Mini の重点監視モードとポリシーに応じてチェック間隔を返す。
        
        Parameters
        ----------
        mini_name : str
            Mini の名前
        
        Returns
        -------
        int
            チェック間隔（秒）
        """
        if self.intensive_monitoring.get(mini_name, False):
            # 重点監視モード: 2秒間隔
            return 2
        
        # 時間帯別設定を取得
        time_settings = self.get_time_based_settings()
        time_interval = time_settings.get("check_interval", self.check_interval)
        
        # Mini固有設定を取得
        mini_policy = self.get_mini_policy(mini_name)
        mini_interval = mini_policy.get("check_interval", time_interval)
        
        return mini_interval
    
    def should_proactive_cleanup(self, mini_name: str) -> bool:
        """
        プロアクティブなポート掃除が必要かどうかを判定（ポリシー対応）。
        
        Parameters
        ----------
        mini_name : str
            Mini の名前
        
        Returns
        -------
        bool
            プロアクティブ掃除が必要な場合 True
        """
        # Mini固有のポリシーを取得
        mini_policy = self.get_mini_policy(mini_name)
        alert_threshold = mini_policy.get("alert_threshold", self.alert_threshold)
        
        score = self.health_scores.get(mini_name, 100.0)
        
        # 健康スコアが低い、または悪化傾向がある場合はプロアクティブ掃除
        if score < alert_threshold:
            return True
        
        # 悪化傾向がある場合
        if self.analyzer_data:
            trends = self.analyzer_data.get("trends", [])
            for trend in trends:
                if trend.get("mini") == mini_name and trend.get("severity") in ("high", "medium"):
                    return True
        
        return False
    
    def get_proactive_cleanup_rate(self, mini_name: str) -> float:
        """
        Mini のプロアクティブ掃除頻度を取得（ポリシー対応）。
        
        Parameters
        ----------
        mini_name : str
            Mini の名前
        
        Returns
        -------
        float
            プロアクティブ掃除頻度（0.0-1.0）
        """
        # 時間帯別設定を取得
        time_settings = self.get_time_based_settings()
        time_rate = time_settings.get("proactive_cleanup_rate", 0.1)
        
        # Mini固有設定を取得
        mini_policy = self.get_mini_policy(mini_name)
        mini_rate = mini_policy.get("proactive_cleanup_rate", time_rate)
        
        return mini_rate
    
    def detect_degradation_trend(self, mini_name: str) -> Optional[Dict[str, Any]]:
        """
        悪化傾向を検出する。
        
        Parameters
        ----------
        mini_name : str
            Mini の名前
        
        Returns
        -------
        Optional[Dict[str, Any]]
            悪化傾向情報（検出時）、None（検出なし）
        """
        if not self.analyzer_data:
            return None
        
        trends = self.analyzer_data.get("trends", [])
        for trend in trends:
            if trend.get("mini") == mini_name:
                return trend
        
        return None
    
    def should_preventive_restart(self, mini_name: str) -> bool:
        """
        事前再起動が必要かどうかを判定（予兆検知、ポリシー対応）。
        
        Parameters
        ----------
        mini_name : str
            Mini の名前
        
        Returns
        -------
        bool
            事前再起動が必要な場合 True
        """
        # Mini固有のポリシーを取得
        mini_policy = self.get_mini_policy(mini_name)
        time_settings = self.get_time_based_settings()
        
        # クールダウン期間を取得（ポリシー対応）
        cooldown = self.policy.get("global", {}).get("preventive_restart_cooldown", 300)
        
        # クールダウン中は再起動しない
        if mini_name in self.preventive_restart_cooldown:
            if time.time() - self.preventive_restart_cooldown[mini_name] < cooldown:
                return False
        
        # 事前再起動の aggressiveness をチェック
        is_aggressive = mini_policy.get("preventive_restart_aggressive", False) or time_settings.get("preventive_restart_aggressive", False)
        
        if not is_aggressive:
            # 非 aggressive モードでは、より厳しい条件が必要
            pass  # 後続の条件をより厳しくする
        
        # 悪化傾向をチェック
        trend = self.detect_degradation_trend(mini_name)
        if trend:
            severity = trend.get("severity", "")
            recent_avg = trend.get("recent_avg", 0.0)
            
            # 高深刻度で、最近の平均ダウン数が高い場合は事前再起動
            if severity == "high" and recent_avg > 2.0:
                return True
            # 中深刻度でも、最近の平均が前の平均の2倍以上なら事前再起動
            elif severity == "medium" and recent_avg > 1.5:
                previous_avg = trend.get("previous_avg", 0.0)
                if previous_avg > 0 and recent_avg >= previous_avg * 2.0:
                    return True
                # aggressive モードでは、より緩い条件でも再起動
                elif is_aggressive and recent_avg > 1.0:
                    return True
        
        # 健康スコアが極端に低く、かつ悪化傾向がある場合
        panic_threshold = mini_policy.get("panic_threshold", self.panic_threshold)
        score = self.health_scores.get(mini_name, 100.0)
        if score < panic_threshold and trend:
            return True
        
        return False
    
    def check_post_restart_errors(self, mini_name: str) -> bool:
        """
        再起動直後のエラー増加をチェック（ポリシー対応）。
        
        Parameters
        ----------
        mini_name : str
            Mini の名前
        
        Returns
        -------
        bool
            エラー増加が検出された場合 True
        """
        if mini_name not in self.last_restart_time:
            return False
        
        # ポリシーから設定を取得
        monitoring_window = self.post_restart_policy.get("monitoring_window", 300)
        error_threshold = self.post_restart_policy.get("error_threshold", 3)
        
        # 再起動から指定時間以内かチェック
        time_since_restart = time.time() - self.last_restart_time[mini_name]
        if time_since_restart > monitoring_window:
            # クリア
            if mini_name in self.restart_error_count:
                del self.restart_error_count[mini_name]
            return False
        
        # エラー回数をチェック
        error_count = self.restart_error_count.get(mini_name, 0)
        if error_count >= error_threshold:
            return True
        
        return False
    
    def record_restart(self, mini_name: str):
        """再起動を記録"""
        self.last_restart_time[mini_name] = time.time()
        self.restart_error_count[mini_name] = 0
        # 事前再起動のクールダウンを設定
        self.preventive_restart_cooldown[mini_name] = time.time()
    
    def record_error(self, mini_name: str):
        """エラーを記録（再起動直後のエラー増加検出用）"""
        if mini_name in self.last_restart_time:
            time_since_restart = time.time() - self.last_restart_time[mini_name]
            if time_since_restart < 300:  # 5分以内
                self.restart_error_count[mini_name] = self.restart_error_count.get(mini_name, 0) + 1
    
    def should_batch_port_cleanup(self) -> List[int]:
        """
        時間帯別のポート障害増加に対応（業務前の一括掃除、ポリシー対応）。
        
        Returns
        -------
        List[int]
            掃除が必要なポートのリスト
        """
        from datetime import datetime
        current_hour = datetime.now().hour
        
        # ポリシーから設定を取得
        batch_hours = self.port_cleanup_policy.get("batch_cleanup_hours", [0, 1, 2, 3, 4, 5, 6])
        batch_threshold = self.port_cleanup_policy.get("batch_cleanup_threshold", 2)
        
        # 特定時間帯にポート障害が増加している場合
        if current_hour in batch_hours:
            # 過去1時間のポート障害数をチェック
            if self.analyzer_data:
                summary = self.analyzer_data.get("summary", {})
                port_cleanup = summary.get("port_cleanup", {})
                
                # ポート掃除が多発しているMiniのポートを取得
                ports_to_clean = []
                for mini_name, count in port_cleanup.items():
                    if count >= batch_threshold:
                        if mini_name in self.config:
                            ports_to_clean.append(self.config[mini_name]["port"])
                
                if ports_to_clean:
                    logger.info(f"[Commander] Batch port cleanup scheduled for {len(ports_to_clean)} ports (hour: {current_hour}, threshold: {batch_threshold})")
                    return ports_to_clean
        
        return []
    
    def recovery_loop(self):
        """
        自動復旧ループ（メインループ）。
        
        5秒周期で Mini の死活をチェックし、落ちた Mini を自動復旧する。
        """
        self.running = True
        logger.info("=" * 60)
        logger.info("🚀 Commander Recovery System Started")
        logger.info(f"Monitoring {len(self.config)} Minis")
        logger.info(f"Check interval: {self.check_interval} seconds")
        logger.info(f"Analyzer poll interval: {self.analyzer_poll_interval} seconds")
        logger.info(f"Alert threshold: {self.alert_threshold}, Panic threshold: {self.panic_threshold}")
        logger.info("=" * 60)
        
        loop_count = 0
        
        while self.running:
            try:
                current_time = time.time()
                
                # AI ナースへの定期ポーリング
                if current_time - self.last_analyzer_poll >= self.analyzer_poll_interval:
                    logger.debug("[Commander] Polling RecoveryAnalyzerMini...")
                    self.poll_analyzer()
                    self.last_analyzer_poll = current_time
                    
                    # 業務前の一括ポート掃除（時間帯別対応）
                    batch_ports = self.should_batch_port_cleanup()
                    for port in batch_ports:
                        # ポートに対応するMini名を探す
                        for name, cfg in self.config.items():
                            if cfg["port"] == port:
                                logger.info(f"[Commander] Batch cleanup: {name} (port {port})")
                                self.cleanup_port(name, port)
                                break
                
                # 各 Mini をチェック
                for mini_name, cfg in self.config.items():
                    port = cfg["port"]
                    
                    # 死活チェック（先に実行）
                    is_alive = self.is_alive(port)
                    
                    # 重点監視モードの判定
                    is_intensive = self.intensive_monitoring.get(mini_name, False)
                    health_score = self.health_scores.get(mini_name, 100.0)
                    
                    # AI アドバイザーによる処置計画を作成（このMini用）
                    ai_plan: Optional[ActionPlan] = None
                    if self.ai_advisor and self.analyzer_data:
                        try:
                            trends = self.analyzer_data.get("trends", [])
                            trend = None
                            for t in trends:
                                if t.get("mini") == mini_name:
                                    trend = t
                                    break
                            
                            ai_plan = self.ai_advisor.analyze_situation(
                                mini_name=mini_name,
                                health_score=health_score,
                                trend=trend,
                                recent_errors=self.restart_error_count.get(mini_name, 0),
                                is_alive=is_alive,
                                time_since_last_restart=(
                                    time.time() - self.last_restart_time[mini_name]
                                    if mini_name in self.last_restart_time
                                    else None
                                ),
                            )
                            
                            # 高優先度の処置計画をログに記録
                            if ai_plan.priority in ("high", "critical"):
                                logger.info(self.ai_advisor.explain_decision(ai_plan))
                        except Exception as e:
                            logger.warning(f"[Commander] Failed to analyze situation for {mini_name}: {e}")
                    
                    # AI アドバイザーによる判断を優先（利用可能な場合）
                    if ai_plan and ai_plan.action_type != "observe":
                        logger.info(f"[Commander] 🤖 AI Advisor decision for {mini_name}: {ai_plan.action_type} (priority: {ai_plan.priority})")
                        
                        # AI アドバイザーの判断に基づいて処置を実行
                        if ai_plan.action_type == "preventive_restart":
                            logger.warning(f"[Commander] 🔮 AI Advisor: Preventive restart for {mini_name}")
                            self._log(
                                mini_name,
                                "ai_preventive_restart",
                                {"reason": ai_plan.reason, "confidence": ai_plan.confidence},
                            )
                            if self.restart_mini(mini_name, cfg):
                                self.record_restart(mini_name)
                                time.sleep(2)
                                continue
                        
                        elif ai_plan.action_type == "intensive":
                            if not is_intensive:
                                logger.info(f"[Commander] 🤖 AI Advisor: Entering intensive monitoring for {mini_name}")
                                self.intensive_monitoring[mini_name] = True
                                self._log(
                                    mini_name,
                                    "ai_intensive_monitoring",
                                    {"reason": ai_plan.reason, "confidence": ai_plan.confidence},
                                )
                        
                        elif ai_plan.action_type == "cleanup":
                            logger.info(f"[Commander] 🤖 AI Advisor: Port cleanup for {mini_name}")
                            self.cleanup_port(mini_name, port)
                            continue  # このループではスキップ
                    
                    # 従来のルールベース判断（AI アドバイザーが利用できない場合、または observe の場合）
                    # 予兆検知: 事前再起動（悪化傾向がある場合）
                    if not ai_plan or ai_plan.action_type == "observe":
                        if self.should_preventive_restart(mini_name):
                            logger.warning(f"[Commander] 🔮 Preventive restart for {mini_name} (trend detected, score: {health_score:.1f})")
                            self._log(
                                mini_name,
                                "preventive_restart",
                                {"health_score": health_score, "reason": "degradation_trend"},
                            )
                            # 事前再起動を実行
                            if self.restart_mini(mini_name, cfg):
                                self.record_restart(mini_name)
                                logger.info(f"[Commander] Preventive restart completed for {mini_name}")
                                time.sleep(2)  # 再起動後少し待機
                                continue  # このループではスキップ
                    
                    # 再起動直後のエラー増加をチェック（ポリシー対応）
                    if self.check_post_restart_errors(mini_name):
                        error_count = self.restart_error_count.get(mini_name, 0)
                        logger.error(f"[Commander] ⚠️ {mini_name} has {error_count} errors after restart - severity increased")
                        self._log(
                            mini_name,
                            "post_restart_error_spike",
                            {"error_count": error_count},
                        )
                        # 深刻度レベルを上げる（重点監視モードを強制、ポリシー対応）
                        auto_intensive = self.post_restart_policy.get("auto_intensive_on_error_spike", True)
                        if auto_intensive:
                            self.intensive_monitoring[mini_name] = True
                    
                    # プロアクティブなポート掃除（健康スコアが低い場合、ポリシー対応）
                    if self.should_proactive_cleanup(mini_name) and not is_intensive:
                        # ポリシーに基づいた頻度でプロアクティブ掃除を実行
                        cleanup_rate = self.get_proactive_cleanup_rate(mini_name)
                        cleanup_interval = int(1.0 / cleanup_rate) if cleanup_rate > 0 else 10
                        if loop_count % cleanup_interval == 0:
                            logger.info(f"[Commander] Proactive port cleanup for {mini_name} (score: {health_score:.1f}, rate: {cleanup_rate})")
                            self.cleanup_port(mini_name, port)
                    
                    if not is_alive:
                        logger.warning(f"[Commander] {mini_name} is DOWN (port {port}), starting recovery...")
                        
                        # AI アドバイザーに確認（再起動すべきか判断）
                        should_restart = True
                        if ai_plan:
                            if ai_plan.action_type == "observe" and ai_plan.priority == "low":
                                # AI アドバイザーが「様子見」を推奨している場合でも、ダウンしている場合は再起動
                                logger.info(f"[Commander] 🤖 AI Advisor suggested 'observe', but Mini is down - restarting anyway")
                            else:
                                logger.info(f"[Commander] 🤖 AI Advisor decision: {ai_plan.action_type} for down Mini")
                        
                        # ダウン検知を進化ログに記録
                        self._log(
                            mini_name,
                            "mini_down",
                            {"port": port, "health_score": health_score, "ai_plan": ai_plan.action_type if ai_plan else "none"},
                        )
                        
                        # 1. Port 上の FIN_WAIT_2 / CLOSE_WAIT を自動修復
                        cleanup_result = self.cleanup_port(mini_name, port)
                        
                        # 2. 少し待ってから Mini を再起動
                        time.sleep(1)
                        restart_success = self.restart_mini(mini_name, cfg)
                        
                        if restart_success:
                            logger.info(f"[Commander] {mini_name} restart command sent")
                            self.record_restart(mini_name)  # 再起動を記録
                            # 再起動後、少し待ってから次のチェック
                            time.sleep(2)
                        else:
                            logger.error(f"[Commander] {mini_name} restart failed")
                            self.record_error(mini_name)  # エラーを記録
                    else:
                        # AI アドバイザーが "restart" を推奨している場合（Mini は生きているが再起動が必要）
                        if ai_plan and ai_plan.action_type == "restart" and ai_plan.priority in ("high", "critical"):
                            logger.warning(f"[Commander] 🤖 AI Advisor: Restart recommended for {mini_name} (reason: {ai_plan.reason})")
                            self._log(
                                mini_name,
                                "ai_recommended_restart",
                                {"reason": ai_plan.reason, "confidence": ai_plan.confidence, "health_score": health_score},
                            )
                            # AI アドバイザーの判断に基づいて再起動
                            if self.restart_mini(mini_name, cfg):
                                self.record_restart(mini_name)
                                time.sleep(2)
                                continue
                        
                        # 健康スコアが極端に低い場合、予防的再起動を検討（既に予兆検知で処理済みの場合はスキップ）
                        if health_score < self.panic_threshold and not is_intensive:
                            # AI アドバイザーまたは予兆検知で処理されていない場合のみ警告
                            if (not ai_plan or ai_plan.action_type == "observe") and not self.should_preventive_restart(mini_name):
                                logger.warning(f"[Commander] ⚠️ {mini_name} has very low health score ({health_score:.1f}), but no clear trend detected")
                        elif is_intensive:
                            logger.debug(f"[Commander] {mini_name} OK (port {port}, intensive monitoring, score: {health_score:.1f})")
                        else:
                            logger.debug(f"[Commander] {mini_name} OK (port {port}, score: {health_score:.1f})")
                
                loop_count += 1
                
                # 動的なチェック間隔（重点監視中の Mini がある場合は短縮、ポリシー対応）
                has_intensive = any(self.intensive_monitoring.values())
                if has_intensive:
                    sleep_interval = 2
                else:
                    # 時間帯別設定を取得
                    time_settings = self.get_time_based_settings()
                    sleep_interval = time_settings.get("check_interval", self.check_interval)
                time.sleep(sleep_interval)
                
            except KeyboardInterrupt:
                logger.info("[Commander] Recovery loop interrupted by user")
                break
            except Exception as e:
                logger.error(f"[Commander] Recovery loop error: {e}")
                time.sleep(self.check_interval)
        
        logger.info("[Commander] Recovery loop stopped")
    
    def stop(self):
        """復旧ループを停止"""
        self.running = False
    
    def get_recovery_history(self) -> list:
        """復旧履歴を取得"""
        return self.recovery_history.copy()


def load_policy(policy_path: Optional[str] = None) -> Dict[str, Any]:
    """
    recovery_policy.json を読み込む。
    
    Parameters
    ----------
    policy_path : Optional[str]
        ポリシーファイルのパス（None の場合はデフォルトパス）
    
    Returns
    -------
    Dict[str, Any]
        ポリシー設定辞書
    """
    if policy_path is None:
        # デフォルト: プロジェクトルートの recovery_policy.json
        base = Path(__file__).resolve().parents[1]  # no_stall_ai
        policy_path = base / "recovery_policy.json"
    
    policy_path = Path(policy_path)
    
    if not policy_path.exists():
        logger.warning(f"Policy file not found: {policy_path}, using defaults")
        return {}
    
    try:
        with open(policy_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.warning(f"Failed to load policy: {e}, using defaults")
        return {}


def load_config(config_path: Optional[str] = None) -> Dict[str, Dict[str, Any]]:
    """
    commander_config.json を読み込む。
    
    Parameters
    ----------
    config_path : Optional[str]
        設定ファイルのパス（None の場合はデフォルトパス）
    
    Returns
    -------
    Dict[str, Dict[str, Any]]
        Mini 設定辞書
    """
    if config_path is None:
        # デフォルト: configs/commander_config.json（優先）、なければルート
        base = Path(__file__).resolve().parents[1]  # no_stall_ai
        config_path = base / "configs" / "commander_config.json"
        if not config_path.exists():
            config_path = base / "commander_config.json"
    
    config_path = Path(config_path)
    
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")
    
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    """メイン関数（スタンドアロン実行用）"""
    try:
        config = load_config()
        recovery = CommanderRecovery(config)
        recovery.recovery_loop()
    except KeyboardInterrupt:
        logger.info("[Commander] Shutting down...")
    except Exception as e:
        logger.error(f"[Commander] Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

