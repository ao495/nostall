"""
factory_hub.py
Factory Hub - Factory Layerの統合管理クラス（最小構成版）

Meta Recovery (C-1) と ELO Ranking (C-2) 対応
"""
from __future__ import annotations

import logging
import time
import uuid
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import threading

logger = logging.getLogger("factory_hub")


class FactoryHub:
    """
    Factory Layerの統合管理クラス（最小構成版）
    
    最小構成でMeta Recovery (C-1) と ELO Ranking (C-2) をサポート
    """
    
    def __init__(
        self,
        base_dir: Optional[str] = None,
        pattern_registry: Optional[Any] = None
    ):
        """
        Parameters
        ----------
        base_dir : Optional[str]
            ベースディレクトリ（デフォルト: "."）
        pattern_registry : Optional[Any]
            Pattern Registryインスタンス
        """
        self.base_dir = Path(base_dir) if base_dir else Path(".")
        self.pattern_registry = pattern_registry
        
        # 実行履歴（最小限）
        self.execution_history: list = []
        
        # Factory Batch System（v2: Optimizer付き） - 遅延初期化
        self.batch_system: Optional[Any] = None
        
        # ログローテーション（LogRotator） - 遅延初期化
        self.log_rotator: Optional[Any] = None
        
        # WatchDogMini（監視・自動復旧） - 遅延初期化
        self.watchdog_mini: Optional[Any] = None
        self.factory_scheduler: Optional[Any] = None  # FactoryScheduler参照（監視用）
        
        # ConfigManager（設定管理） - 遅延初期化
        self.config_manager: Optional[Any] = None
        
        # ExplorationModeManager（探索モード管理） - 遅延初期化
        self.exploration_mode_manager: Optional[Any] = None
        
        # ReportGenerator（レポート生成） - 遅延初期化
        self.report_generator: Optional[Any] = None
        
        # 第2層設計ハンドラー（遅延初期化）
        self.deviation_handler: Optional[Any] = None
        self.cognitive_load_handler: Optional[Any] = None
        self.exit_handler: Optional[Any] = None
        self.observability_handler: Optional[Any] = None
        self.responsibility_handler: Optional[Any] = None
        self.granularity_handler: Optional[Any] = None
        
        # バックグラウンドジョブ管理（LoopHeal用）
        self._loop_heal_jobs: Dict[str, Dict[str, Any]] = {}
        self._loop_heal_jobs_lock = threading.Lock()
        self._loop_heal_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="loop_heal_")
        
        # Miniインスタンスを即時初期化（遅延ではなく確実に初期化）
        print("[FactoryHub] 🚀 Initializing all minis...")
        logger.info("[FactoryHub] Initializing all minis...")
        
        try:
            from .self_test_mini import SelfTestMini
            
            self.self_test_mini = SelfTestMini(
                base_dir=str(self.base_dir),
                scripts_dir="scripts"
            )
            print("[FactoryHub] ✅ SelfTestMini initialized")
            logger.info("[FactoryHub] SelfTestMini initialized")
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to initialize SelfTestMini: {e}", exc_info=True)
            print(f"[FactoryHub] ❌ Failed to initialize SelfTestMini: {e}")
            self.self_test_mini = None
        
        logger.info("[FactoryHub] Initialized (minimal mode with C-1 and C-2 support)")
        print("[FactoryHub] ✅ Initialized (minimal mode with C-1 and C-2 support)")
    
    # === C-1: Meta Recovery Coordination ===
    
    def meta_recovery_coordinate(self) -> Dict[str, Any]:
        """
        メタ復旧を実行（Commander協調復旧）
        
        Returns
        -------
        Dict[str, Any]
            メタ復旧の実行結果
        """
        start_time = time.time()
        operation = "meta_recovery"
        
        try:
            from .meta_recovery_coordinator import MetaRecoveryCoordinator
            from .auto_heal_mini import AutoHealMini
            
            auto_heal_mini = self._get_auto_heal_mini()
            if not auto_heal_mini:
                return {
                    "status": "error",
                    "message": "AutoHealMini not available",
                    "error_type": "mini_not_available"
                }
            
            coordinator = MetaRecoveryCoordinator(
                factory_hub=self,
                auto_heal_mini=auto_heal_mini,
                pattern_registry=self.pattern_registry,
                elo_scorer=None  # ELO Scorerは必要に応じて初期化
            )
            
            result = coordinator.run_meta_recovery_cycle()
            
            execution_time_ms = (time.time() - start_time) * 1000
            
            # パターン学習に記録
            if self.pattern_registry and result.get("status") == "ok":
                self._log_factory_pattern(
                    operation=operation,
                    result=result,
                    execution_time_ms=execution_time_ms,
                    metadata={
                        "anomalies_detected": len(result.get("monitoring", {}).get("anomalies", [])),
                        "commands_issued": result.get("recovery", {}).get("commands_issued", 0),
                        "recovery_rate": result.get("recovery", {}).get("overall_recovery", {}).get("recovery_rate", 0)
                    }
                )
            
            result["execution_time_ms"] = execution_time_ms
            return result
            
        except Exception as e:
            logger.error(f"[FactoryHub] Meta recovery failed: {e}", exc_info=True)
            execution_time_ms = (time.time() - start_time) * 1000
            
            return {
                "status": "error",
                "message": f"Meta recovery failed: {str(e)}",
                "error_type": "meta_recovery_error",
                "execution_time_ms": execution_time_ms
            }
    
    # === C-2: ELO Ranking ===
    
    def freeze_elo(self, mini_name: str, elo_value: Optional[float] = None) -> Dict[str, Any]:
        """
        MiniのELOスコアを固定（Adaptive ELO Freeze）
        
        Parameters
        ----------
        mini_name : str
            Miniの名前
        elo_value : Optional[float]
            固定するELO値（Noneの場合は現在のELOを固定）
        
        Returns
        -------
        Dict[str, Any]
            Freeze実行結果
        """
        try:
            from .recovery_elo_scorer import RecoveryELOScorer
            
            elo_scorer = RecoveryELOScorer(pattern_registry=self.pattern_registry)
            result = elo_scorer.freeze_elo(mini_name, elo_value)
            
            logger.info(f"[FactoryHub] ELO frozen for {mini_name}: {result}")
            return result
            
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to freeze ELO for {mini_name}: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Failed to freeze ELO: {str(e)}"
            }
    
    def unfreeze_elo(self, mini_name: str) -> Dict[str, Any]:
        """
        MiniのELOスコア固定を解除
        
        Parameters
        ----------
        mini_name : str
            Miniの名前
        
        Returns
        -------
        Dict[str, Any]
            Unfreeze実行結果
        """
        try:
            from .recovery_elo_scorer import RecoveryELOScorer
            
            elo_scorer = RecoveryELOScorer(pattern_registry=self.pattern_registry)
            result = elo_scorer.unfreeze_elo(mini_name)
            
            logger.info(f"[FactoryHub] ELO unfrozen for {mini_name}: {result}")
            return result
            
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to unfreeze ELO for {mini_name}: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Failed to unfreeze ELO: {str(e)}"
            }
    
    def get_elo_freeze_status(self) -> Dict[str, Any]:
        """
        ELO Freeze状態を取得
        
        Returns
        -------
        Dict[str, Any]
            Freeze状態情報
        """
        try:
            from .recovery_elo_scorer import RecoveryELOScorer
            
            elo_scorer = RecoveryELOScorer(pattern_registry=self.pattern_registry)
            result = elo_scorer.get_freeze_status()
            
            return {
                "status": "ok",
                **result
            }
            
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to get freeze status: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Failed to get freeze status: {str(e)}"
            }
    
    def get_elo_rankings(self) -> Dict[str, Any]:
        """
        Mini別のELOランキングを取得
        
        Returns
        -------
        Dict[str, Any]
            ELOランキング
        """
        try:
            from .recovery_elo_scorer import RecoveryELOScorer
            
            if not self.pattern_registry:
                return {
                    "status": "error",
                    "message": "Pattern Registry not available"
                }
            
            elo_scorer = RecoveryELOScorer(pattern_registry=self.pattern_registry)
            
            # 各MiniのELOスコアを計算
            minis_to_score = [
                "testpypi", "github_release", "test_runner",
                "package_checker", "auto_version", "stripe",
                "sales_tracker", "auto_reinvest"
            ]
            
            for mini_name in minis_to_score:
                elo_scorer.calculate_mini_elo(mini_name)
            
            # ランキングを取得
            sorted_rankings = elo_scorer.get_elo_rankings()
            
            return {
                "status": "ok",
                "rankings": sorted_rankings,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to get ELO rankings: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Failed to get ELO rankings: {str(e)}"
            }
    
    # === 内部メソッド ===
    
    def _get_auto_heal_mini(self):
        """AutoHealMiniインスタンスを取得（遅延初期化）"""
        try:
            from .auto_heal_mini import AutoHealMini
            base_dir = self.base_dir
            return AutoHealMini(
                base_dir=str(base_dir),
                pattern_registry=self.pattern_registry
            )
        except Exception as e:
            logger.warning(f"[FactoryHub] AutoHealMini not available: {e}")
            return None
    
    def _get_report_generator(self):
        """ReportGeneratorインスタンスを取得（遅延初期化）"""
        if self.report_generator is None:
            try:
                from .report_generator import ReportGenerator
                self.report_generator = ReportGenerator(base_dir=self.base_dir, factory_hub=self)
                logger.info("[FactoryHub] ReportGenerator initialized")
            except Exception as e:
                logger.warning(f"[FactoryHub] ReportGenerator not available: {e}")
                return None
        return self.report_generator
    
    def _get_deviation_handler(self):
        """DeviationHandlerインスタンスを取得（遅延初期化）"""
        if self.deviation_handler is None:
            try:
                from .deviation_handler import DeviationHandler
                self.deviation_handler = DeviationHandler(base_dir=self.base_dir)
                logger.info("[FactoryHub] DeviationHandler initialized")
            except Exception as e:
                logger.warning(f"[FactoryHub] DeviationHandler not available: {e}")
                return None
        return self.deviation_handler
    
    def _get_cognitive_load_handler(self):
        """CognitiveLoadHandlerインスタンスを取得（遅延初期化）"""
        if self.cognitive_load_handler is None:
            try:
                from .cognitive_load_handler import CognitiveLoadHandler
                self.cognitive_load_handler = CognitiveLoadHandler(base_dir=self.base_dir)
                logger.info("[FactoryHub] CognitiveLoadHandler initialized")
            except Exception as e:
                logger.warning(f"[FactoryHub] CognitiveLoadHandler not available: {e}")
                return None
        return self.cognitive_load_handler
    
    def _get_exit_handler(self):
        """ExitHandlerインスタンスを取得（遅延初期化）"""
        if self.exit_handler is None:
            try:
                from .exit_handler import ExitHandler
                self.exit_handler = ExitHandler(base_dir=self.base_dir)
                logger.info("[FactoryHub] ExitHandler initialized")
            except Exception as e:
                logger.warning(f"[FactoryHub] ExitHandler not available: {e}")
                return None
        return self.exit_handler
    
    def _get_observability_handler(self):
        """ObservabilityHandlerインスタンスを取得（遅延初期化）"""
        if self.observability_handler is None:
            try:
                from .observability_handler import ObservabilityHandler
                self.observability_handler = ObservabilityHandler(base_dir=self.base_dir)
                logger.info("[FactoryHub] ObservabilityHandler initialized")
            except Exception as e:
                logger.warning(f"[FactoryHub] ObservabilityHandler not available: {e}")
                return None
        return self.observability_handler
    
    def _get_responsibility_handler(self):
        """ResponsibilityHandlerインスタンスを取得（遅延初期化）"""
        if self.responsibility_handler is None:
            try:
                from .responsibility_handler import ResponsibilityHandler
                self.responsibility_handler = ResponsibilityHandler(base_dir=self.base_dir)
                logger.info("[FactoryHub] ResponsibilityHandler initialized")
            except Exception as e:
                logger.warning(f"[FactoryHub] ResponsibilityHandler not available: {e}")
                return None
        return self.responsibility_handler
    
    def _get_granularity_handler(self):
        """GranularityHandlerインスタンスを取得（遅延初期化）"""
        if self.granularity_handler is None:
            try:
                from .granularity_handler import GranularityHandler
                # 観測設計ハンドラーと連携
                observability = self._get_observability_handler()
                self.granularity_handler = GranularityHandler(
                    base_dir=self.base_dir,
                    observability_handler=observability
                )
                logger.info("[FactoryHub] GranularityHandler initialized")
            except Exception as e:
                logger.warning(f"[FactoryHub] GranularityHandler not available: {e}")
                return None
        return self.granularity_handler
    
    def _log_factory_pattern(
        self,
        operation: str,
        result: Dict[str, Any],
        execution_time_ms: float,
        metadata: Dict[str, Any]
    ) -> Optional[str]:
        """
        Factory Layerの実行結果をパターンとして記録
        
        Parameters
        ----------
        operation : str
            操作名
        result : Dict[str, Any]
            実行結果
        execution_time_ms : float
            実行時間（ミリ秒）
        metadata : Dict[str, Any]
            追加メタデータ
        
        Returns
        -------
        Optional[str]
            パターンハッシュ（記録成功時）
        """
        if not self.pattern_registry:
            return None
        
        try:
            success = result.get("status") == "ok"
            
            # Pattern Registryに記録
            pattern_hash = self.pattern_registry.register_pattern(
                step_sequence=[operation],
                success_rate=1.0 if success else 0.0,
                avg_duration_ms=execution_time_ms,
                avg_confidence=0.8,
                execution_count=1,
                metadata={
                    "factory_operation": operation,
                    **metadata
                }
            )
            
            logger.info(f"[FactoryHub] Pattern logged: {pattern_hash} (success={success})")
            return pattern_hash
            
        except Exception as e:
            logger.warning(f"[FactoryHub] Failed to log pattern: {e}")
            return None
    
    # === スタブメソッド（他のエンドポイント用） ===
    # これらのメソッドは他のFactory機能で使用されるが、最小構成では未実装
    
    def get_status(
        self,
        package_name: Optional[str] = None,
        repository: Optional[str] = None,
        version: Optional[str] = None
    ) -> Dict[str, Any]:
        """スタブ: パッケージステータス取得（未実装）"""
        return {
            "status": "ok",
            "packages": [],
            "releases": []
        }
    
    def get_dashboard_data(self) -> Dict[str, Any]:
        """スタブ: ダッシュボードデータ取得（最小限の実装）"""
        return {
            "status": "ok",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "statistics": {
                "total_operations": len(self.execution_history),
                "successful_operations": sum(1 for h in self.execution_history if h.get("status") == "ok"),
                "failed_operations": sum(1 for h in self.execution_history if h.get("status") != "ok"),
                "success_rate": 0.0,
                "operations_by_type": {},
                "average_execution_time_ms": 0.0
            },
            "minis_status": {
                "testpypi": True,
                "github_release": True,
                "test_runner": True,
                "package_checker": True,
                "auto_version": True,
                "stripe": True,
                "sales_tracker": True,
                "auto_reinvest": True
            },
            "recent_history": [],
            "reports": {
                "latest_sales_report": None,
                "latest_reinvest_report": None
            }
        }
    
    def generate_weekly_report(self, send_notification: bool = True) -> Dict[str, Any]:
        """
        週次レポートを生成
        
        Parameters
        ----------
        send_notification : bool
            通知を送信するか（デフォルト: True）
        
        Returns
        -------
        Dict[str, Any]
            週次レポートデータ
        """
        try:
            # ReportGeneratorを取得（遅延初期化）
            report_gen = self._get_report_generator()
            if not report_gen:
                return {
                    "status": "error",
                    "message": "ReportGenerator not available"
                }
            
            # 週次レポートを生成
            report = report_gen.generate_weekly_report()
            
            # レポートを保存
            report_path = report_gen.save_report(report)
            
            # Slackメッセージを生成
            slack_message = report_gen.format_slack_message(report)
            
            # 通知を送信（必要に応じて）
            if send_notification:
                try:
                    # Notifierを取得（存在する場合）
                    if hasattr(self, '_get_notifier'):
                        notifier = self._get_notifier()
                        if notifier and hasattr(notifier, 'notify_weekly_report'):
                            notifier.notify_weekly_report(slack_message)
                            logger.info("[FactoryHub] Weekly report notification sent")
                    else:
                        logger.debug("[FactoryHub] Notifier not available, skipping notification")
                except Exception as e:
                    logger.warning(f"[FactoryHub] Failed to send notification: {e}")
            
            return {
                "status": "ok",
                "report": report,
                "report_path": str(report_path),
                "slack_message": slack_message,
                "generated_at": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to generate weekly report: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Failed to generate weekly report: {str(e)}"
            }
    
    def run_check(self, package_path: Optional[str] = None) -> Dict[str, Any]:
        """スタブ: パッケージチェック（未実装）"""
        return {
            "status": "error",
            "message": "Package check not implemented in minimal mode"
        }
    
    def auto_version(
        self,
        package_path: Optional[str] = None,
        since_tag: Optional[str] = None,
        force_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """スタブ: 自動バージョン更新（未実装）"""
        return {
            "status": "error",
            "message": "Auto version not implemented in minimal mode"
        }
    
    def auto_heal(
        self,
        log_content: Optional[str] = None,
        test_results: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """スタブ: 自己修復（未実装）"""
        return {
            "status": "error",
            "message": "Auto heal not implemented in minimal mode"
        }
    
    # === Auto Restart Mini ===
    
    def restart_commander(self, force: bool = False, wait_for_health: bool = True) -> Dict[str, Any]:
        """
        Commander APIを再起動
        
        Parameters
        ----------
        force : bool
            強制停止するか（デフォルト: False）
        wait_for_health : bool
            再起動後に健康チェックを待つか（デフォルト: True）
        
        Returns
        -------
        Dict[str, Any]
            再起動結果
        """
        try:
            from .auto_restart_mini import AutoRestartMini
            
            restart_mini = AutoRestartMini(
                commander_port=8000,
                commander_host="0.0.0.0",
                base_dir=str(self.base_dir)
            )
            
            result = restart_mini.restart_commander(force=force, wait_for_health=wait_for_health)
            
            return result
            
        except Exception as e:
            logger.error(f"[FactoryHub] Restart commander failed: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Restart failed: {str(e)}",
                "error_type": "restart_error"
            }
    
    def get_batch_system(self) -> Any:
        """
        Factory Batch Systemインスタンスを取得
        
        Returns
        -------
        Any
            FactoryBatchSystemインスタンス
        """
        # 既に初期化済みなら再利用
        if self.batch_system is not None:
            return self.batch_system
        
        try:
            from .factory_batch import FactoryBatchSystem
            self.batch_system = FactoryBatchSystem(
                factory_hub=self,
                base_dir=self.base_dir,
                batch_size=1,
                interval_seconds=60.0,
            )
            logger.info("[FactoryHub] FactoryBatchSystem initialized")
            return self.batch_system
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to get batch system: {e}", exc_info=True)
            self.batch_system = None
            return None
    
    def run_batch_cycle(self) -> Dict[str, Any]:
        """
        バッチサイクルを1回実行
        
        Returns
        -------
        Dict[str, Any]
            バッチ実行結果
        """
        try:
            batch_system = self.get_batch_system()
            if not batch_system:
                return {
                    "status": "error",
                    "message": "Factory Batch System not available"
                }
            
            result = batch_system.run_batch_cycle()
            return result
            
        except Exception as e:
            logger.error(f"[FactoryHub] Batch cycle failed: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Batch cycle failed: {str(e)}"
            }
    
    def run_batch_loop(
        self,
        max_iterations: Optional[int] = None,
        batch_size: int = 1,
        interval_seconds: float = 60.0,
        stop_on_error: bool = False
    ) -> Dict[str, Any]:
        """
        連続バッチループを実行
        
        Parameters
        ----------
        max_iterations : Optional[int]
            最大反復回数（Noneの場合は無制限）
        batch_size : int
            1回のバッチで生成するMini数
        interval_seconds : float
            バッチ間の待機時間（秒）
        stop_on_error : bool
            エラー時に停止するか
        
        Returns
        -------
        Dict[str, Any]
            ループ実行結果
        """
        try:
            batch_system = self.get_batch_system()
            if not batch_system:
                return {
                    "status": "error",
                    "message": "Factory Batch System not available"
                }
            
            # パラメータを上書き（次回以降の基準にもなる）
            batch_system.batch_size = batch_size
            batch_system.interval_seconds = interval_seconds
            
            result = batch_system.run_continuous_loop(
                max_iterations=max_iterations,
                stop_on_error=stop_on_error
            )
            
            return result
            
        except Exception as e:
            logger.error(f"[FactoryHub] Batch loop failed: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Batch loop failed: {str(e)}"
            }
    
    def get_batch_status(self) -> Dict[str, Any]:
        """
        バッチシステムの状態を取得
        
        Returns
        -------
        Dict[str, Any]
            状態情報
        """
        try:
            batch_system = self.get_batch_system()
            if not batch_system:
                return {
                    "status": "error",
                    "message": "Factory Batch System not available"
                }
            
            return batch_system.get_batch_status()
            
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to get batch status: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Failed to get batch status: {str(e)}"
            }
    
    def get_optimizer_status(self) -> Dict[str, Any]:
        """
        Batch Optimizer（Factory Batch System v2）の状態を取得
        
        Returns
        -------
        Dict[str, Any]
            Optimizer状態情報
        """
        try:
            batch_system = self.get_batch_system()
            if not batch_system:
                return {
                    "status": "error",
                    "message": "Factory Batch System not available",
                    "error_type": "batch_system_not_available",
                }
            
            optimizer = getattr(batch_system, "optimizer", None)
            if optimizer is None:
                return {
                    "status": "error",
                    "message": "Batch Optimizer not available",
                    "error_type": "optimizer_not_available",
                }
            
            return {
                "status": "ok",
                "optimizer": optimizer.to_dict(),
            }
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to get optimizer status: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Failed to get optimizer status: {str(e)}",
                "error_type": "optimizer_status_error",
            }
    
    def get_restart_status(self) -> Dict[str, Any]:
        """
        AutoRestartMiniの状態を取得
        
        Returns
        -------
        Dict[str, Any]
            状態情報
        """
        try:
            from .auto_restart_mini import AutoRestartMini
            
            restart_mini = AutoRestartMini(
                commander_port=8000,
                commander_host="0.0.0.0",
                base_dir=str(self.base_dir)
            )
            
            return restart_mini.get_status()
            
        except Exception as e:
            logger.error(f"[FactoryHub] Get restart status failed: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Status check failed: {str(e)}"
            }
    
    # === Self Test Mini ===
    
    def run_self_tests(
        self,
        test_patterns: Optional[List[str]] = None,
        timeout_per_test: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        自己検証テストを実行
        
        Parameters
        ----------
        test_patterns : Optional[List[str]]
            実行するテストパターン（Noneの場合はすべて実行）
        timeout_per_test : Optional[float]
            テストあたりのタイムアウト（秒）
            デフォルト: 30.0（LoopHeal用に短縮）
        
        Returns
        -------
        Dict[str, Any]
            テスト実行結果
        """
        try:
            from .self_test_mini import SelfTestMini
            
            # LoopHeal用途ではタイムアウトを短縮（デフォルト5分→30秒）
            timeout_per_test = timeout_per_test or 30.0
            
            test_mini = SelfTestMini(
                base_dir=str(self.base_dir),
                scripts_dir="scripts",
                timeout_per_test=timeout_per_test
            )
            
            result = test_mini.run_all_tests(
                test_patterns=test_patterns,
                timeout_per_test=timeout_per_test
            )
            
            # ログをエクスポート
            log_path = test_mini.export_test_log()
            result["log_path"] = log_path
            
            return result
            
        except Exception as e:
            logger.error(f"[FactoryHub] Self test failed: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Self test failed: {str(e)}",
                "error_type": "self_test_error"
            }
    
    def restart_and_test(
        self,
        force_restart: bool = False,
        test_patterns: Optional[List[str]] = None,
        wait_for_health: bool = True
    ) -> Dict[str, Any]:
        """
        再起動→テストの統合ループを実行
        
        Parameters
        ----------
        force_restart : bool
            強制再起動するか（デフォルト: False）
        test_patterns : Optional[List[str]]
            実行するテストパターン（Noneの場合はすべて実行）
        wait_for_health : bool
            再起動後に健康チェックを待つか（デフォルト: True）
        
        Returns
        -------
        Dict[str, Any]
            再起動→テストの実行結果
        """
        start_time = time.time()
        
        try:
            # 1. 再起動
            restart_result = self.restart_commander(
                force=force_restart,
                wait_for_health=wait_for_health
            )
            
            if restart_result.get("status") not in ["completed", "already_running"]:
                return {
                    "status": "error",
                    "stage": "restart",
                    "restart_result": restart_result,
                    "execution_time_ms": (time.time() - start_time) * 1000
                }
            
            # 2. 少し待機（再起動後の安定化）
            time.sleep(2.0)
            
            # 3. テスト実行
            test_result = self.run_self_tests(test_patterns=test_patterns)
            
            result = {
                "status": "completed",
                "restart_result": restart_result,
                "test_result": test_result,
                "execution_time_ms": (time.time() - start_time) * 1000,
                "completed_at": datetime.now(timezone.utc).isoformat()
            }
            
            logger.info(f"[FactoryHub] Restart→Test loop completed: "
                       f"Restart={restart_result.get('status')}, "
                       f"Tests={test_result.get('passed', 0)}/{test_result.get('total_tests', 0)} passed")
            
            return result
            
        except Exception as e:
            logger.error(f"[FactoryHub] Restart→Test loop failed: {e}", exc_info=True)
            return {
                "status": "error",
                "error": str(e),
                "execution_time_ms": (time.time() - start_time) * 1000
            }
    
    # === Loop Heal Mini (PDCA自動化) ===
    
    def run_loop_heal(
        self,
        test_patterns: Optional[List[str]] = None,
        max_iterations: int = 3,
        skip_tests: bool = False
    ) -> Dict[str, Any]:
        """
        PDCA自動化ループを実行
        
        Parameters
        ----------
        test_patterns : Optional[List[str]]
            実行するテストパターン（Noneの場合はすべて実行）
        max_iterations : int
            最大反復回数（デフォルト: 3）
        skip_tests : bool
            テスト実行をスキップする（デフォルト: False、デバッグ用）
        
        Returns
        -------
        Dict[str, Any]
            PDCAループ実行結果
        """
        try:
            from .loop_heal_mini import LoopHealMini
            from .auto_heal_mini import AutoHealMini
            from .self_test_mini import SelfTestMini
            from .recovery_elo_scorer import RecoveryELOScorer
            
            # 必要なMiniを初期化（再利用可能なインスタンスを使用）
            auto_heal_mini = self._get_auto_heal_mini()
            
            # SelfTestMiniは既に__init__で初期化済み（再利用）
            self_test_mini = self.self_test_mini
            
            if self_test_mini is None:
                logger.error("[FactoryHub] SelfTestMini not available (not initialized in __init__)")
                print("[FactoryHub] ❌ SelfTestMini not available (not initialized in __init__)")
                return {
                    "status": "error",
                    "message": "SelfTestMini not available",
                    "error_type": "self_test_mini_not_available"
                }
            
            logger.info(f"[FactoryHub] Using SelfTestMini: {self_test_mini is not None}")
            print(f"[FactoryHub] ✅ SelfTestMini available: {self_test_mini is not None}")
            
            elo_scorer = None
            if self.pattern_registry:
                elo_scorer = RecoveryELOScorer(pattern_registry=self.pattern_registry)
            
            # LoopHealMiniを初期化
            loop_heal = LoopHealMini(
                factory_hub=self,
                auto_heal_mini=auto_heal_mini,
                self_test_mini=self_test_mini,
                elo_scorer=elo_scorer,
                pattern_registry=self.pattern_registry,
                max_iterations=max_iterations,
                skip_tests=skip_tests
            )
            
            logger.info(f"[FactoryHub] LoopHealMini initialized with self_test_mini={self_test_mini is not None}")
            print(f"[FactoryHub] ✅ LoopHealMini initialized with self_test_mini={self_test_mini is not None}")
            
            # PDCAループを実行
            result = loop_heal.run_pdca_loop(test_patterns=test_patterns)
            
            # LoopHeal完了時に、探索モード切替履歴のmetrics_afterを更新
            self._update_exploration_mode_after_metrics(result)
            
            # LoopHeal完了時に、ロールバックチェックを自動実行（Guardrail③自動化）
            self._auto_check_rollback()
            
            return result
            
        except Exception as e:
            logger.error(f"[FactoryHub] Loop heal failed: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Loop heal failed: {str(e)}",
                "error_type": "loop_heal_error"
            }
    
    def _update_exploration_mode_after_metrics(self, loopheal_result: Dict[str, Any]):
        """
        LoopHeal完了時に、探索モード切替履歴のmetrics_afterを更新
        
        Parameters
        ----------
        loopheal_result : Dict[str, Any]
            LoopHeal実行結果
        """
        try:
            exploration_manager = self.get_exploration_mode_manager()
            if not exploration_manager:
                return  # ExplorationModeManagerがない場合はスキップ
            
            # LoopHealが正常完了した場合のみ更新
            if loopheal_result.get("status") != "completed":
                return
            
            # metrics_afterを構築
            success_rate = loopheal_result.get("success_rate", 0.0)
            # success_rateが百分率（100.0）の場合、0.0-1.0に正規化
            if success_rate > 1.0:
                success_rate = success_rate / 100.0
            
            metrics_after = {
                "success_rate": success_rate,
                "elo_delta": loopheal_result.get("elo_delta", 0.0),
                "improvements_applied": loopheal_result.get("improvements_applied", 0),
                "overall_status": loopheal_result.get("overall_status", "unknown"),
                "iterations": loopheal_result.get("iterations", 0),
                "execution_time_ms": loopheal_result.get("execution_time_ms", 0),
                "evaluated_at": datetime.now(timezone.utc).isoformat()
            }
            
            # 最後の切替時刻を取得して更新
            if exploration_manager.current_mode == "hybrid":
                last_switch_time = exploration_manager.hybrid_last_switch_time
                updated = exploration_manager.update_after_metrics(
                    switch_timestamp=last_switch_time,
                    metrics_after=metrics_after
                )
                
                if updated:
                    logger.info(
                        f"[FactoryHub] Exploration mode after metrics updated: "
                        f"success_rate={success_rate:.2f}, elo_delta={metrics_after.get('elo_delta', 0):.2f}"
                    )
            else:
                # Safe/Aggressiveモードの場合も更新（最後の切替履歴を更新）
                # mode_historyから最後の切替時刻を取得
                if exploration_manager.mode_history:
                    last_switch = exploration_manager.mode_history[-1]
                    switch_timestamp_str = last_switch.get("changed_at")
                    if switch_timestamp_str:
                        try:
                            from datetime import datetime
                            switch_timestamp = datetime.fromisoformat(
                                switch_timestamp_str.replace("Z", "+00:00")
                            )
                            updated = exploration_manager.update_after_metrics(
                                switch_timestamp=switch_timestamp,
                                metrics_after=metrics_after
                            )
                            
                            if updated:
                                logger.info(
                                    f"[FactoryHub] Exploration mode after metrics updated: "
                                    f"success_rate={success_rate:.2f}, elo_delta={metrics_after.get('elo_delta', 0):.2f}"
                                )
                        except Exception as e:
                            logger.debug(f"[FactoryHub] Failed to parse switch timestamp: {e}")
                            
        except Exception as e:
            # 更新失敗は警告のみ（LoopHealの結果には影響しない）
            logger.warning(f"[FactoryHub] Failed to update exploration mode after metrics: {e}")
    
    def _auto_check_rollback(self):
        """
        LoopHeal完了時に自動的にロールバックチェックを実行（Guardrail③自動化）
        """
        try:
            exploration_manager = self.get_exploration_mode_manager()
            if not exploration_manager:
                return  # ExplorationModeManagerがない場合はスキップ
            
            # ロールバックチェックを実行
            rollback_result = exploration_manager.check_and_rollback()
            
            if rollback_result.get("status") == "ok":
                rollback_count = rollback_result.get("rollback_count", 0)
                if rollback_count > 0:
                    rollbacks = rollback_result.get("rollbacks", [])
                    for rb in rollbacks:
                        logger.warning(
                            f"[FactoryHub] Auto-rollback applied: "
                            f"{rb['parameter']} {rb['rolled_back_from']:.3f} → {rb['rolled_back_to']:.3f} "
                            f"(Reason: {rb.get('reason', 'N/A')})"
                        )
                    print(
                        f"[FactoryHub] 🔄 自動ロールバック: {rollback_count}個の調整を元に戻しました"
                    )
                else:
                    logger.debug("[FactoryHub] Auto-rollback check: No rollbacks needed")
        except Exception as e:
            # ロールバックチェック失敗は警告のみ（LoopHealの結果には影響しない）
            logger.warning(f"[FactoryHub] Failed to auto-check rollback: {e}")
    
    def run_loop_heal_background(
        self,
        test_patterns: Optional[List[str]] = None,
        max_iterations: int = 3,
        skip_tests: bool = False
    ) -> str:
        """
        PDCA自動化ループをバックグラウンドで実行
        
        Parameters
        ----------
        test_patterns : Optional[List[str]]
            実行するテストパターン（Noneの場合はすべて実行）
        max_iterations : int
            最大反復回数（デフォルト: 3）
        
        Returns
        -------
        str
            ジョブID
        """
        job_id = str(uuid.uuid4())
        
        # ジョブ状態を初期化
        with self._loop_heal_jobs_lock:
            self._loop_heal_jobs[job_id] = {
                "job_id": job_id,
                "status": "running",
                "started_at": datetime.now(timezone.utc).isoformat(),
                "result": None,
                "error": None,
                "max_iterations": max_iterations,
                "test_patterns": test_patterns
            }
        
        def _run_in_background():
            """バックグラウンドで実行する関数"""
            try:
                logger.info(f"[FactoryHub] Starting background loop-heal job: {job_id}")
                
                # 通常のrun_loop_healを実行
                result = self.run_loop_heal(
                    test_patterns=test_patterns,
                    max_iterations=max_iterations,
                    skip_tests=skip_tests
                )
                
                # v2.1: LoopHeal完了後にBatchOptimizerに結果を自動送信
                try:
                    if result and result.get("status") in ["completed", "ok"]:
                        batch_system = self.get_batch_system()
                        if batch_system and hasattr(batch_system, "optimizer") and batch_system.optimizer:
                            success_rate = result.get("success_rate", 0.0)
                            # success_rate が百分率（100.0）の場合、0.0-1.0に正規化
                            if success_rate > 1.0:
                                success_rate = success_rate / 100.0
                            
                            execution_time_ms = result.get("execution_time_ms", 0)
                            avg_time = execution_time_ms / 1000.0 if execution_time_ms > 0 else 0.0
                            
                            elo_delta = result.get("elo_delta", 0.0)
                            elo_variance = abs(elo_delta)  # 絶対値で揺らぎとして扱う
                            
                            batch_system.optimizer.record_metrics(
                                success_rate=success_rate,
                                avg_time=avg_time,
                                elo_variance=elo_variance
                            )
                            
                            logger.info(
                                f"[FactoryHub] LoopHeal metrics sent to BatchOptimizer: "
                                f"success_rate={success_rate:.2f}, avg_time={avg_time:.3f}s, elo_variance={elo_variance:.4f}"
                            )
                            print(
                                f"[FactoryHub] ✅ LoopHeal→Optimizer統合: "
                                f"success_rate={success_rate:.2f}, avg_time={avg_time:.3f}s"
                            )
                except Exception as opt_error:
                    # Optimizer統合が失敗してもLoopHealの結果は保存する
                    logger.warning(f"[FactoryHub] Failed to send LoopHeal metrics to Optimizer: {opt_error}")
                    print(f"[FactoryHub] ⚠️ Optimizer統合エラー（無視）: {opt_error}")
                
                # 結果を保存
                with self._loop_heal_jobs_lock:
                    if job_id in self._loop_heal_jobs:
                        self._loop_heal_jobs[job_id].update({
                            "status": "completed",
                            "completed_at": datetime.now(timezone.utc).isoformat(),
                            "result": result
                        })
                
                logger.info(f"[FactoryHub] Background loop-heal job completed: {job_id}")
                
            except Exception as e:
                logger.error(f"[FactoryHub] Background loop-heal job failed: {job_id}, error: {e}", exc_info=True)
                
                # エラーを保存
                with self._loop_heal_jobs_lock:
                    if job_id in self._loop_heal_jobs:
                        self._loop_heal_jobs[job_id].update({
                            "status": "failed",
                            "completed_at": datetime.now(timezone.utc).isoformat(),
                            "error": str(e)
                        })
        
        # バックグラウンドで実行
        self._loop_heal_executor.submit(_run_in_background)
        
        logger.info(f"[FactoryHub] Background loop-heal job submitted: {job_id}")
        return job_id
    
    def get_loop_heal_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """
        バックグラウンドLoopHealジョブの状態を取得
        
        Parameters
        ----------
        job_id : str
            ジョブID
        
        Returns
        -------
        Optional[Dict[str, Any]]
            ジョブ状態（存在しない場合はNone）
        """
        with self._loop_heal_jobs_lock:
            return self._loop_heal_jobs.get(job_id)
    
    # === Log Rotation (Phase 1: ログ圧縮・整理) ===
    
    def get_log_rotator(self) -> Any:
        """
        LogRotatorインスタンスを取得
        
        Returns
        -------
        Any
            LogRotatorインスタンス
        """
        # 既に初期化済みなら再利用
        if self.log_rotator is not None:
            return self.log_rotator
        
        try:
            from .log_rotator import LogRotator
            self.log_rotator = LogRotator(
                base_dir=self.base_dir,
                days_before_compress=1,
                days_before_delete=None  # デフォルトでは削除しない
            )
            logger.info("[FactoryHub] LogRotator initialized")
            return self.log_rotator
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to get log rotator: {e}", exc_info=True)
            self.log_rotator = None
            return None
    
    def rotate_logs(self, target_date: Optional[datetime] = None) -> Dict[str, Any]:
        """
        ログローテーションを実行
        
        Parameters
        ----------
        target_date : Optional[datetime]
            処理対象の日付（Noneの場合は昨日）
        
        Returns
        -------
        Dict[str, Any]
            ローテーション結果
        """
        try:
            log_rotator = self.get_log_rotator()
            if not log_rotator:
                return {
                    "status": "error",
                    "message": "LogRotator not available"
                }
            
            result = log_rotator.rotate_logs(target_date=target_date)
            return result
            
        except Exception as e:
            logger.error(f"[FactoryHub] Log rotation failed: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Log rotation failed: {str(e)}"
            }
    
    def set_factory_scheduler(self, scheduler: Any):
        """
        FactoryScheduler参照を設定（WatchDogMini用）
        
        Parameters
        ----------
        scheduler : Any
            FactorySchedulerインスタンス
        """
        self.factory_scheduler = scheduler
        logger.info("[FactoryHub] FactoryScheduler reference set for WatchDogMini")
    
    def get_log_statistics(self) -> Dict[str, Any]:
        """
        ログ統計情報を取得
        
        Returns
        -------
        Dict[str, Any]
            ログ統計
        """
        try:
            log_rotator = self.get_log_rotator()
            if not log_rotator:
                return {
                    "status": "error",
                    "message": "LogRotator not available"
                }
            
            stats = log_rotator.get_log_statistics()
            return {
                "status": "ok",
                "statistics": stats
            }
            
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to get log statistics: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Failed to get log statistics: {str(e)}"
            }
    
    # === WatchDogMini (Phase 1: Recovery Loop) ===
    
    def get_watchdog_mini(self) -> Any:
        """
        WatchDogMiniインスタンスを取得
        
        Returns
        -------
        Any
            WatchDogMiniインスタンス
        """
        # 既に初期化済みなら再利用
        if self.watchdog_mini is not None:
            return self.watchdog_mini
        
        try:
            from .watchdog_mini import WatchDogMini
            self.watchdog_mini = WatchDogMini(
                factory_hub=self,
                check_interval_seconds=60.0,
                consecutive_failures_threshold=3,
                enable_auto_recovery=True
            )
            logger.info("[FactoryHub] WatchDogMini initialized")
            return self.watchdog_mini
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to get watchdog mini: {e}", exc_info=True)
            self.watchdog_mini = None
            return None
    
    def start_watchdog_monitoring(self) -> Dict[str, Any]:
        """
        WatchDog監視を開始
        
        Returns
        -------
        Dict[str, Any]
            開始結果
        """
        try:
            watchdog = self.get_watchdog_mini()
            if not watchdog:
                return {
                    "status": "error",
                    "message": "WatchDogMini not available"
                }
            
            result = watchdog.start_monitoring()
            return result
            
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to start watchdog monitoring: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Failed to start watchdog monitoring: {str(e)}"
            }
    
    def stop_watchdog_monitoring(self) -> Dict[str, Any]:
        """
        WatchDog監視を停止
        
        Returns
        -------
        Dict[str, Any]
            停止結果
        """
        try:
            watchdog = self.get_watchdog_mini()
            if not watchdog:
                return {
                    "status": "error",
                    "message": "WatchDogMini not available"
                }
            
            result = watchdog.stop_monitoring()
            return result
            
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to stop watchdog monitoring: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Failed to stop watchdog monitoring: {str(e)}"
            }
    
    def get_watchdog_status(self) -> Dict[str, Any]:
        """
        WatchDog監視状態を取得
        
        Returns
        -------
        Dict[str, Any]
            監視状態
        """
        try:
            watchdog = self.get_watchdog_mini()
            if not watchdog:
                return {
                    "status": "error",
                    "message": "WatchDogMini not available"
                }
            
            status = watchdog.get_status()
            return {
                "status": "ok",
                **status
            }
            
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to get watchdog status: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Failed to get watchdog status: {str(e)}"
            }
    
    # === Config Manager (Phase 1: Config Reload) ===
    
    def get_config_manager(self) -> Any:
        """
        ConfigManagerインスタンスを取得
        
        Returns
        -------
        Any
            ConfigManagerインスタンス
        """
        # 既に初期化済みなら再利用
        if self.config_manager is not None:
            return self.config_manager
        
        try:
            from .config_manager import ConfigManager
            self.config_manager = ConfigManager(base_dir=self.base_dir)
            logger.info("[FactoryHub] ConfigManager initialized")
            return self.config_manager
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to get config manager: {e}", exc_info=True)
            self.config_manager = None
            return None
    
    def reload_config(self) -> Dict[str, Any]:
        """
        設定を再読み込みし、各コンポーネントに適用
        
        Returns
        -------
        Dict[str, Any]
            リロード結果
        """
        try:
            config_manager = self.get_config_manager()
            if not config_manager:
                return {
                    "status": "error",
                    "message": "ConfigManager not available"
                }
            
            # 設定を再読み込み
            new_config = config_manager.reload_config()
            factory_config = config_manager.get_factory_config()
            
            applied_changes = []
            
            # WatchDog 設定を適用
            watchdog_config = factory_config.get("watchdog", {})
            if watchdog_config:
                watchdog = self.get_watchdog_mini()
                if watchdog:
                    # 設定を更新（実行中の監視に影響する設定のみ）
                    if "check_interval_seconds" in watchdog_config:
                        watchdog.check_interval_seconds = watchdog_config["check_interval_seconds"]
                        applied_changes.append("watchdog.check_interval_seconds")
                    if "consecutive_failures_threshold" in watchdog_config:
                        watchdog.consecutive_failures_threshold = watchdog_config["consecutive_failures_threshold"]
                        applied_changes.append("watchdog.consecutive_failures_threshold")
                    if "enable_auto_recovery" in watchdog_config:
                        watchdog.enable_auto_recovery = watchdog_config["enable_auto_recovery"]
                        applied_changes.append("watchdog.enable_auto_recovery")
            
            # Scheduler 設定を適用（LoopHeal 自動実行）
            scheduler_config = factory_config.get("scheduler", {})
            if scheduler_config and self.factory_scheduler:
                loop_heal_auto_config = scheduler_config.get("loop_heal_auto", {})
                if loop_heal_auto_config:
                    enabled = loop_heal_auto_config.get("enabled", False)
                    
                    # 探索モードからパラメータを取得
                    exploration_mode = self.get_exploration_mode_manager()
                    if exploration_mode:
                        loop_heal_config = exploration_mode.get_loop_heal_config()
                        interval = loop_heal_config.get("interval_seconds", 300)
                        max_iterations = loop_heal_config.get("max_iterations", 3)
                    else:
                        interval = loop_heal_auto_config.get("interval_seconds", 300)
                        max_iterations = factory_config.get("loop_heal", {}).get("max_iterations", 3)
                    
                    if enabled:
                        self.factory_scheduler.schedule_loop_heal_auto(
                            interval_seconds=interval,
                            max_iterations=max_iterations,
                            skip_tests=factory_config.get("loop_heal", {}).get("skip_tests", False)
                        )
                        applied_changes.append("scheduler.loop_heal_auto")
                    else:
                        # 無効化
                        try:
                            self.factory_scheduler.remove_job("loop_heal_auto")
                            applied_changes.append("scheduler.loop_heal_auto (removed)")
                        except Exception:
                            pass
            
            # 探索モード設定を適用
            exploration_config = factory_config.get("exploration_mode", {})
            if exploration_config:
                current_mode = exploration_config.get("current_mode", "safe")
                exploration_mode = self.get_exploration_mode_manager()
                if exploration_mode and exploration_mode.current_mode != current_mode:
                    self.set_exploration_mode(current_mode, apply_immediately=True)
                    applied_changes.append(f"exploration_mode.current_mode → {current_mode}")
                
                # Log Rotation スケジュール設定
                log_rotation_config = scheduler_config.get("log_rotation", {})
                if log_rotation_config:
                    if log_rotation_config.get("enabled", True):
                        self.factory_scheduler.schedule_log_rotation(
                            hour=log_rotation_config.get("hour", 3),
                            minute=log_rotation_config.get("minute", 0),
                            timezone_str=log_rotation_config.get("timezone", "UTC")
                        )
                        applied_changes.append("scheduler.log_rotation")
            
            logger.info(f"[FactoryHub] Config reloaded, applied changes: {applied_changes}")
            
            return {
                "status": "ok",
                "config_loaded_at": config_manager.config_loaded_at.isoformat() if config_manager.config_loaded_at else None,
                "applied_changes": applied_changes,
                "factory_config": factory_config
            }
            
        except Exception as e:
            logger.error(f"[FactoryHub] Config reload failed: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Config reload failed: {str(e)}"
            }
    
    def get_config_status(self) -> Dict[str, Any]:
        """
        設定管理の状態を取得
        
        Returns
        -------
        Dict[str, Any]
            設定状態
        """
        try:
            config_manager = self.get_config_manager()
            if not config_manager:
                return {
                    "status": "error",
                    "message": "ConfigManager not available"
                }
            
            status = config_manager.get_status()
            return {
                "status": "ok",
                **status
            }
            
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to get config status: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Failed to get config status: {str(e)}"
            }
    
    # === Exploration Mode Manager (Phase 2: 探索モード) ===
    
    def get_exploration_mode_manager(self) -> Any:
        """
        ExplorationModeManagerインスタンスを取得
        
        Returns
        -------
        Any
            ExplorationModeManagerインスタンス
        """
        # 既に初期化済みなら再利用
        if self.exploration_mode_manager is not None:
            return self.exploration_mode_manager
        
        try:
            from .exploration_mode import ExplorationModeManager
            
            # ConfigManagerから初期モードを取得
            config_manager = self.get_config_manager()
            initial_mode = "safe"  # デフォルト
            if config_manager:
                factory_config = config_manager.get_factory_config()
                exploration_config = factory_config.get("exploration_mode", {})
                initial_mode = exploration_config.get("current_mode", "safe")
            
            self.exploration_mode_manager = ExplorationModeManager(
                initial_mode=initial_mode,
                factory_hub=self
            )
            logger.info(f"[FactoryHub] ExplorationModeManager initialized with mode: {initial_mode}")
            return self.exploration_mode_manager
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to get exploration mode manager: {e}", exc_info=True)
            self.exploration_mode_manager = None
            return None
    
    def set_exploration_mode(
        self,
        mode: str,
        apply_immediately: bool = True
    ) -> Dict[str, Any]:
        """
        探索モードを設定
        
        Parameters
        ----------
        mode : str
            モード（"safe", "aggressive", "hybrid"）
        apply_immediately : bool
            即座に適用するか（デフォルト: True）
        
        Returns
        -------
        Dict[str, Any]
            設定結果
        """
        try:
            manager = self.get_exploration_mode_manager()
            if not manager:
                return {
                    "status": "error",
                    "message": "ExplorationModeManager not available"
                }
            
            result = manager.set_mode(mode, apply_immediately=apply_immediately)
            
            # ConfigManagerにも保存（オプション）
            if apply_immediately:
                config_manager = self.get_config_manager()
                if config_manager:
                    factory_config = config_manager.get_factory_config()
                    if "exploration_mode" not in factory_config:
                        factory_config["exploration_mode"] = {}
                    factory_config["exploration_mode"]["current_mode"] = mode
            
            logger.info(f"[FactoryHub] Exploration mode set to: {mode}")
            return result
            
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to set exploration mode: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Failed to set exploration mode: {str(e)}"
            }
    
    def get_exploration_mode_status(self) -> Dict[str, Any]:
        """
        探索モードの状態を取得
        
        Returns
        -------
        Dict[str, Any]
            探索モード状態
        """
        try:
            manager = self.get_exploration_mode_manager()
            if not manager:
                return {
                    "status": "error",
                    "message": "ExplorationModeManager not available"
                }
            
            status = manager.get_status()
            return {
                "status": "ok",
                **status
            }
            
        except Exception as e:
            logger.error(f"[FactoryHub] Failed to get exploration mode status: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Failed to get exploration mode status: {str(e)}"
            }
    
    def restart_test_and_heal(
        self,
        force_restart: bool = False,
        test_patterns: Optional[List[str]] = None,
        wait_for_health: bool = True,
        max_pdca_iterations: int = 3
    ) -> Dict[str, Any]:
        """
        完全自律ループ: 再起動→テスト→PDCA改善
        
        Parameters
        ----------
        force_restart : bool
            強制再起動するか（デフォルト: False）
        test_patterns : Optional[List[str]]
            実行するテストパターン（Noneの場合はすべて実行）
        wait_for_health : bool
            再起動後に健康チェックを待つか（デフォルト: True）
        max_pdca_iterations : int
            PDCAループの最大反復回数（デフォルト: 3）
        
        Returns
        -------
        Dict[str, Any]
            完全自律ループ実行結果
        """
        start_time = time.time()
        
        try:
            # 1. 再起動
            restart_result = self.restart_commander(
                force=force_restart,
                wait_for_health=wait_for_health
            )
            
            if restart_result.get("status") not in ["completed", "already_running"]:
                return {
                    "status": "error",
                    "stage": "restart",
                    "restart_result": restart_result,
                    "execution_time_ms": (time.time() - start_time) * 1000
                }
            
            # 2. 初期テスト
            time.sleep(2.0)  # 安定化待機
            initial_test_result = self.run_self_tests(test_patterns=test_patterns)
            
            # 3. PDCAループ
            loop_heal_result = self.run_loop_heal(
                test_patterns=test_patterns,
                max_iterations=max_pdca_iterations
            )
            
            # 最終健康チェック
            final_health = None
            try:
                from .auto_restart_mini import AutoRestartMini
                restart_mini = AutoRestartMini(
                    commander_port=8000,
                    commander_host="0.0.0.0",
                    base_dir=str(self.base_dir)
                )
                health = restart_mini.check_commander_health()
                final_health = {
                    "status": health.get("status", "unknown"),
                    "score": 1.0 if health.get("status") == "healthy" else 0.5 if health.get("status") == "timeout" else 0.0,
                    "response_time_ms": health.get("response_time_ms", 0)
                }
            except Exception as e:
                logger.warning(f"[FactoryHub] Final health check failed: {e}")
            
            # ログをエクスポート
            log_path = None
            try:
                timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
                log_dir = self.base_dir / "logs" / "factory_tests"
                log_dir.mkdir(parents=True, exist_ok=True)
                log_path = str(log_dir / f"restart_test_heal_{timestamp}.json")
                
                log_data = {
                    "restart_result": restart_result,
                    "initial_test_result": initial_test_result,
                    "loop_heal_result": loop_heal_result,
                    "final_health": final_health,
                    "execution_time_ms": (time.time() - start_time) * 1000,
                    "completed_at": datetime.now(timezone.utc).isoformat()
                }
                
                import json
                with open(log_path, "w", encoding="utf-8") as f:
                    json.dump(log_data, f, indent=2, ensure_ascii=False)
                
                logger.info(f"[FactoryHub] Log exported: {log_path}")
            except Exception as e:
                logger.warning(f"[FactoryHub] Log export failed: {e}")
            
            result = {
                "status": "ok",
                "restart_result": {
                    "status": "success" if restart_result.get("status") == "completed" else restart_result.get("status"),
                    "duration_sec": round(restart_result.get("execution_time_ms", 0) / 1000, 2),
                    "pid": restart_result.get("start_result", {}).get("pid"),
                    "port": 8000
                },
                "initial_test_result": {
                    "passed": initial_test_result.get("passed", 0),
                    "failed": initial_test_result.get("failed", 0),
                    "total": initial_test_result.get("total_tests", 0),
                    "duration_ms": round(initial_test_result.get("execution_time_ms", 0), 2)
                },
                "loop_heal_result": {
                    "iterations": loop_heal_result.get("iterations", 0),
                    "improvements_applied": loop_heal_result.get("improvements_applied", 0),
                    "elo_delta": loop_heal_result.get("elo_delta", 0.0)
                },
                "final_health": final_health,
                "execution_summary": {
                    "total_duration_sec": round((time.time() - start_time), 2),
                    "log_saved_to": log_path
                }
            }
            
            logger.info(f"[FactoryHub] Restart→Test→Heal loop completed: "
                       f"{result['execution_time_ms']:.1f}ms")
            
            return result
            
        except Exception as e:
            logger.error(f"[FactoryHub] Restart→Test→Heal loop failed: {e}", exc_info=True)
            return {
                "status": "error",
                "error": str(e),
                "execution_time_ms": (time.time() - start_time) * 1000
            }
