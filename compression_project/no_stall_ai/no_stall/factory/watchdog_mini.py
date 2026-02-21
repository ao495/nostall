"""
watchdog_mini.py
WatchDogMini - Factory Layer 監視・自動復旧システム

Scheduler / FactoryHub / Commander の生存監視と異常時の自動復旧
"""
from __future__ import annotations

import logging
import time
import threading
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone, timedelta
from collections import deque

logger = logging.getLogger("watchdog_mini")


class WatchDogMini:
    """
    Factory Layer 監視・自動復旧システム
    
    Scheduler、FactoryHub、Commander を監視し、異常を検知した際に
    自動復旧アクション（LoopHeal、Restart など）を実行
    """
    
    def __init__(
        self,
        factory_hub: Any,
        check_interval_seconds: float = 60.0,
        health_check_timeout: float = 10.0,
        consecutive_failures_threshold: int = 3,
        enable_auto_recovery: bool = True
    ):
        """
        Parameters
        ----------
        factory_hub : Any
            FactoryHub インスタンス
        check_interval_seconds : float
            監視チェック間隔（秒、デフォルト: 60.0）
        health_check_timeout : float
            健康チェックのタイムアウト（秒、デフォルト: 10.0）
        consecutive_failures_threshold : int
            連続失敗閾値（この回数連続で失敗したら復旧アクションを実行、デフォルト: 3）
        enable_auto_recovery : bool
            自動復旧を有効にするか（デフォルト: True）
        """
        self.factory_hub = factory_hub
        self.check_interval_seconds = check_interval_seconds
        self.health_check_timeout = health_check_timeout
        self.consecutive_failures_threshold = consecutive_failures_threshold
        self.enable_auto_recovery = enable_auto_recovery
        
        # 監視状態
        self.monitoring_enabled = False
        self.monitoring_thread: Optional[threading.Thread] = None
        self.stop_event = threading.Event()
        
        # 監視履歴（直近N件を保持）
        self.check_history: deque = deque(maxlen=100)
        self.failure_counts: Dict[str, int] = {
            "scheduler": 0,
            "factory_hub": 0,
            "commander": 0
        }
        
        # 復旧アクション履歴
        self.recovery_history: List[Dict[str, Any]] = []
        
        logger.info(
            f"[WatchDogMini] Initialized "
            f"(interval={check_interval_seconds}s, threshold={consecutive_failures_threshold}, "
            f"auto_recovery={'enabled' if enable_auto_recovery else 'disabled'})"
        )
    
    def start_monitoring(self) -> Dict[str, Any]:
        """
        監視を開始
        
        Returns
        -------
        Dict[str, Any]
            開始結果
        """
        if self.monitoring_enabled:
            return {
                "status": "already_running",
                "message": "Monitoring is already running"
            }
        
        self.monitoring_enabled = True
        self.stop_event.clear()
        
        self.monitoring_thread = threading.Thread(
            target=self._monitoring_loop,
            name="WatchDogMini-monitor",
            daemon=True
        )
        self.monitoring_thread.start()
        
        logger.info("[WatchDogMini] Monitoring started")
        return {
            "status": "started",
            "check_interval_seconds": self.check_interval_seconds,
            "started_at": datetime.now(timezone.utc).isoformat()
        }
    
    def stop_monitoring(self) -> Dict[str, Any]:
        """
        監視を停止
        
        Returns
        -------
        Dict[str, Any]
            停止結果
        """
        if not self.monitoring_enabled:
            return {
                "status": "not_running",
                "message": "Monitoring is not running"
            }
        
        self.monitoring_enabled = False
        self.stop_event.set()
        
        if self.monitoring_thread and self.monitoring_thread.is_alive():
            self.monitoring_thread.join(timeout=5.0)
        
        logger.info("[WatchDogMini] Monitoring stopped")
        return {
            "status": "stopped",
            "stopped_at": datetime.now(timezone.utc).isoformat()
        }
    
    def _monitoring_loop(self):
        """監視ループ（バックグラウンドスレッド）"""
        logger.info("[WatchDogMini] Monitoring loop started")
        
        while not self.stop_event.wait(self.check_interval_seconds):
            try:
                check_result = self.check_all_services()
                self.check_history.append(check_result)
                
                # 異常検知と復旧アクション
                if self.enable_auto_recovery:
                    self._evaluate_and_recover(check_result)
                
                # Hybrid Mode評価（探索モードの自動切替）
                if self.factory_hub:
                    try:
                        exploration_mode = self.factory_hub.get_exploration_mode_manager()
                        if exploration_mode and exploration_mode.current_mode == "hybrid":
                            switch_result = exploration_mode.evaluate_and_switch()
                            if switch_result:
                                logger.info(
                                    f"[WatchDogMini] Hybrid mode switched: "
                                    f"{switch_result.get('previous_mode')} → {switch_result.get('new_mode')}"
                                )
                    except Exception as e:
                        logger.debug(f"[WatchDogMini] Hybrid mode evaluation failed: {e}")
                
            except Exception as e:
                logger.error(f"[WatchDogMini] Monitoring loop error: {e}", exc_info=True)
        
        logger.info("[WatchDogMini] Monitoring loop stopped")
    
    def check_all_services(self) -> Dict[str, Any]:
        """
        全サービスの状態をチェック
        
        Returns
        -------
        Dict[str, Any]
            チェック結果
        """
        check_start = time.time()
        
        result = {
            "check_id": f"check_{int(check_start)}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "scheduler": self._check_scheduler(),
            "factory_hub": self._check_factory_hub(),
            "commander": self._check_commander(),
            "execution_time_ms": (time.time() - check_start) * 1000
        }
        
        # 全体の健康状態を判定
        all_healthy = (
            result["scheduler"]["status"] == "healthy" and
            result["factory_hub"]["status"] == "healthy" and
            result["commander"]["status"] == "healthy"
        )
        
        result["overall_status"] = "healthy" if all_healthy else "unhealthy"
        
        return result
    
    def _check_scheduler(self) -> Dict[str, Any]:
        """Scheduler の状態をチェック"""
        try:
            # FactoryHub経由でSchedulerをチェック
            scheduler = getattr(self.factory_hub, 'factory_scheduler', None)
            
            if scheduler is None:
                return {
                    "status": "not_available",
                    "message": "FactoryScheduler reference not set"
                }
            
            # Schedulerが有効か確認
            if not hasattr(scheduler, 'scheduler') or scheduler.scheduler is None:
                return {
                    "status": "not_initialized",
                    "message": "Scheduler not initialized"
                }
            
            # ジョブ一覧を取得できるか確認
            try:
                jobs = scheduler.get_scheduled_jobs()
                return {
                    "status": "healthy",
                    "job_count": len(jobs),
                    "jobs": [job.get("id") for job in jobs]
                }
            except Exception as e:
                return {
                    "status": "error",
                    "error": str(e)
                }
                
        except Exception as e:
            logger.warning(f"[WatchDogMini] Scheduler check failed: {e}")
            return {
                "status": "error",
                "error": str(e)
            }
    
    def _check_factory_hub(self) -> Dict[str, Any]:
        """FactoryHub の状態をチェック"""
        try:
            # FactoryHub が応答するか確認
            if self.factory_hub is None:
                return {
                    "status": "not_available",
                    "message": "FactoryHub instance is None"
                }
            
            # 基本的なメソッドが呼び出せるか確認
            try:
                status = self.factory_hub.get_dashboard_data()
                if status.get("status") == "ok":
                    return {
                        "status": "healthy",
                        "message": "FactoryHub is responsive"
                    }
                else:
                    return {
                        "status": "unhealthy",
                        "message": f"FactoryHub returned status: {status.get('status')}"
                    }
            except Exception as e:
                return {
                    "status": "error",
                    "error": str(e)
                }
                
        except Exception as e:
            logger.warning(f"[WatchDogMini] FactoryHub check failed: {e}")
            return {
                "status": "error",
                "error": str(e)
            }
    
    def _check_commander(self) -> Dict[str, Any]:
        """Commander の状態をチェック"""
        try:
            from .auto_restart_mini import AutoRestartMini
            
            restart_mini = AutoRestartMini(
                commander_port=8000,
                commander_host="0.0.0.0",
                base_dir=str(self.factory_hub.base_dir)
            )
            
            health = restart_mini.check_commander_health(timeout=self.health_check_timeout)
            
            if health.get("status") == "healthy":
                return {
                    "status": "healthy",
                    "response_time_ms": health.get("response_time_ms", 0)
                }
            else:
                return {
                    "status": health.get("status", "unknown"),
                    "error": health.get("error")
                }
                
        except Exception as e:
            logger.warning(f"[WatchDogMini] Commander check failed: {e}")
            return {
                "status": "error",
                "error": str(e)
            }
    
    def _evaluate_and_recover(self, check_result: Dict[str, Any]):
        """
        チェック結果を評価し、必要に応じて復旧アクションを実行
        
        Parameters
        ----------
        check_result : Dict[str, Any]
            チェック結果
        """
        timestamp = check_result["timestamp"]
        
        # 各サービスの状態を評価
        services_to_check = ["scheduler", "factory_hub", "commander"]
        
        for service_name in services_to_check:
            service_status = check_result.get(service_name, {}).get("status", "unknown")
            
            if service_status not in ["healthy"]:
                # 失敗カウントを増加
                self.failure_counts[service_name] += 1
                
                # 閾値を超えた場合、復旧アクションを実行
                if self.failure_counts[service_name] >= self.consecutive_failures_threshold:
                    logger.warning(
                        f"[WatchDogMini] Service '{service_name}' failed {self.failure_counts[service_name]} times, "
                        f"triggering recovery action"
                    )
                    
                    recovery_result = self._trigger_recovery(service_name, check_result)
                    self.recovery_history.append(recovery_result)
                    
                    # カウントをリセット（復旧アクション実行後）
                    self.failure_counts[service_name] = 0
            else:
                # 正常な場合はカウントをリセット
                if self.failure_counts[service_name] > 0:
                    logger.info(
                        f"[WatchDogMini] Service '{service_name}' recovered, resetting failure count"
                    )
                    self.failure_counts[service_name] = 0
    
    def _trigger_recovery(
        self,
        service_name: str,
        check_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        復旧アクションを実行
        
        Parameters
        ----------
        service_name : str
            サービス名
        check_result : Dict[str, Any]
            チェック結果
        
        Returns
        -------
        Dict[str, Any]
            復旧結果
        """
        recovery_start = time.time()
        recovery_id = f"recovery_{int(recovery_start)}"
        
        logger.info(f"[WatchDogMini] Triggering recovery for '{service_name}' (id: {recovery_id})")
        
        try:
            if service_name == "commander":
                # Commander の再起動
                result = self.factory_hub.restart_commander(
                    force=False,
                    wait_for_health=True
                )
                
                return {
                    "recovery_id": recovery_id,
                    "service": service_name,
                    "action": "restart_commander",
                    "result": result,
                    "success": result.get("status") == "completed",
                    "execution_time_ms": (time.time() - recovery_start) * 1000,
                    "triggered_at": datetime.now(timezone.utc).isoformat()
                }
            
            elif service_name == "factory_hub":
                # FactoryHub の状態が悪い場合、LoopHeal を実行して改善を試みる
                result = self.factory_hub.run_loop_heal_background(
                    test_patterns=None,
                    max_iterations=1,
                    skip_tests=False
                )
                
                return {
                    "recovery_id": recovery_id,
                    "service": service_name,
                    "action": "run_loop_heal",
                    "job_id": result,
                    "success": True,
                    "execution_time_ms": (time.time() - recovery_start) * 1000,
                    "triggered_at": datetime.now(timezone.utc).isoformat()
                }
            
            elif service_name == "scheduler":
                # Scheduler の復旧は難しいため、ログのみ
                logger.warning(
                    f"[WatchDogMini] Scheduler recovery not implemented, "
                    f"manual intervention may be required"
                )
                
                return {
                    "recovery_id": recovery_id,
                    "service": service_name,
                    "action": "log_only",
                    "success": False,
                    "message": "Scheduler recovery not implemented",
                    "execution_time_ms": (time.time() - recovery_start) * 1000,
                    "triggered_at": datetime.now(timezone.utc).isoformat()
                }
            
            else:
                return {
                    "recovery_id": recovery_id,
                    "service": service_name,
                    "action": "unknown",
                    "success": False,
                    "message": f"Unknown service: {service_name}",
                    "execution_time_ms": (time.time() - recovery_start) * 1000,
                    "triggered_at": datetime.now(timezone.utc).isoformat()
                }
                
        except Exception as e:
            logger.error(f"[WatchDogMini] Recovery action failed: {e}", exc_info=True)
            return {
                "recovery_id": recovery_id,
                "service": service_name,
                "action": "error",
                "success": False,
                "error": str(e),
                "execution_time_ms": (time.time() - recovery_start) * 1000,
                "triggered_at": datetime.now(timezone.utc).isoformat()
            }
    
    def get_status(self) -> Dict[str, Any]:
        """
        監視状態を取得
        
        Returns
        -------
        Dict[str, Any]
            監視状態
        """
        recent_checks = list(self.check_history)[-10:] if self.check_history else []
        
        return {
            "status": "ok",
            "monitoring_enabled": self.monitoring_enabled,
            "check_interval_seconds": self.check_interval_seconds,
            "consecutive_failures_threshold": self.consecutive_failures_threshold,
            "enable_auto_recovery": self.enable_auto_recovery,
            "failure_counts": self.failure_counts.copy(),
            "total_checks": len(self.check_history),
            "recent_checks": recent_checks,
            "recovery_count": len(self.recovery_history),
            "last_recovery": self.recovery_history[-1] if self.recovery_history else None,
            "checked_at": datetime.now(timezone.utc).isoformat()
        }

