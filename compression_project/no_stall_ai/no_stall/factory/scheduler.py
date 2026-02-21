"""
scheduler.py
Factory Layer定期実行スケジューラー

週次経営レポートなどの定期タスクを自動実行
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime, timezone

try:
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger
    from apscheduler.triggers.interval import IntervalTrigger
    try:
        from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
        JOBSTORE_AVAILABLE = True
    except ImportError:
        # SQLAlchemy がインストールされていない場合は Job Store なしで動作
        SQLAlchemyJobStore = None
        JOBSTORE_AVAILABLE = False
    APSCHEDULER_AVAILABLE = True
except ImportError:
    APSCHEDULER_AVAILABLE = False
    BackgroundScheduler = None
    CronTrigger = None
    IntervalTrigger = None
    SQLAlchemyJobStore = None
    JOBSTORE_AVAILABLE = False

logger = logging.getLogger("factory_scheduler")


class FactoryScheduler:
    """
    Factory Layer定期実行スケジューラー
    
    週次経営レポートなどの定期タスクを自動実行
    """
    
    def __init__(
        self,
        factory_hub: Optional[Any] = None,
        base_dir: Optional[Path] = None
    ):
        """
        Parameters
        ----------
        factory_hub : Optional[Any]
            Factory Hubインスタンス
        base_dir : Optional[Path]
            プロジェクトルートディレクトリ
        """
        if not APSCHEDULER_AVAILABLE:
            logger.warning("[FactoryScheduler] APScheduler not available. Install with: pip install apscheduler")
            self.scheduler = None
            return
        
        self.factory_hub = factory_hub
        if base_dir is None:
            base_dir = Path(__file__).resolve().parents[2]  # no_stall_ai
        self.base_dir = Path(base_dir)
        
        # Job Store ディレクトリを準備
        self.jobstore_dir = self.base_dir / "data" / "scheduler"
        self.jobstore_dir.mkdir(parents=True, exist_ok=True)
        self.jobstore_path = self.jobstore_dir / "scheduler_jobs.sqlite"
        
        # スケジューラーを初期化（SQLite Job Store で永続化、可能な場合）
        if JOBSTORE_AVAILABLE and SQLAlchemyJobStore:
            try:
                # 絶対パスを使用（Windowsでも動作するように）
                jobstore_url = f"sqlite:///{self.jobstore_path.absolute()}"
                
                jobstores = {
                    'default': SQLAlchemyJobStore(url=jobstore_url)
                }
                
                self.scheduler = BackgroundScheduler(jobstores=jobstores)
                self.scheduler.start()
                
                # 既存ジョブの復元状況をログ
                existing_jobs = self.scheduler.get_jobs()
                if existing_jobs:
                    logger.info(
                        f"[FactoryScheduler] Scheduler initialized with {len(existing_jobs)} persistent job(s) restored: "
                        f"{[job.id for job in existing_jobs]}"
                    )
                    print(
                        f"[FactoryScheduler] ✅ スケジューラー初期化完了（永続化有効）: "
                        f"{len(existing_jobs)}個のジョブを復元しました"
                    )
                else:
                    logger.info("[FactoryScheduler] Scheduler initialized with persistent job store (no jobs found)")
                    print("[FactoryScheduler] ✅ スケジューラー初期化完了（永続化有効）")
            except Exception as e:
                # Job Store 初期化に失敗した場合は通常モードで動作
                logger.warning(f"[FactoryScheduler] Failed to initialize job store: {e}. Using in-memory scheduler.")
                print(f"[FactoryScheduler] ⚠️ Job Store初期化失敗、メモリモードで動作: {e}")
                self.scheduler = BackgroundScheduler()
                self.scheduler.start()
                logger.info("[FactoryScheduler] Scheduler initialized (in-memory mode)")
        else:
            # SQLAlchemy が利用できない場合は通常モード
            self.scheduler = BackgroundScheduler()
            self.scheduler.start()
            logger.info("[FactoryScheduler] Scheduler initialized (in-memory mode - SQLAlchemy not available)")
            print("[FactoryScheduler] ⚠️ 永続化機能は利用できません（SQLAlchemy未インストール）")
    
    def schedule_weekly_report(
        self,
        day_of_week: int = 0,  # 0=Monday, 6=Sunday
        hour: int = 9,
        minute: int = 0,
        timezone_str: str = "UTC"
    ) -> bool:
        """
        週次経営レポートを定期実行に登録
        
        Parameters
        ----------
        day_of_week : int
            実行曜日（0=月曜日, 6=日曜日）
        hour : int
            実行時刻（時）
        minute : int
            実行時刻（分）
        timezone_str : str
            タイムゾーン
        
        Returns
        -------
        bool
            登録成功したかどうか
        """
        if not self.scheduler:
            logger.error("[FactoryScheduler] Scheduler not available")
            return False
        
        if not self.factory_hub:
            logger.error("[FactoryScheduler] Factory Hub not available")
            return False
        
        try:
            # 週次レポート生成ジョブを登録
            self.scheduler.add_job(
                func=self._generate_weekly_report_job,
                trigger=CronTrigger(
                    day_of_week=day_of_week,
                    hour=hour,
                    minute=minute,
                    timezone=timezone_str
                ),
                id="weekly_report",
                name="Weekly Business Report",
                replace_existing=True
            )
            
            logger.info(
                f"[FactoryScheduler] Weekly report scheduled: "
                f"Every {['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'][day_of_week]} "
                f"at {hour:02d}:{minute:02d} ({timezone_str})"
            )
            return True
            
        except Exception as e:
            logger.error(f"[FactoryScheduler] Failed to schedule weekly report: {e}")
            return False
    
    def schedule_daily_report(
        self,
        hour: int = 9,
        minute: int = 0,
        timezone_str: str = "UTC"
    ) -> bool:
        """
        日次レポートを定期実行に登録（将来の拡張用）
        
        Parameters
        ----------
        hour : int
            実行時刻（時）
        minute : int
            実行時刻（分）
        timezone_str : str
            タイムゾーン
        
        Returns
        -------
        bool
            登録成功したかどうか
        """
        if not self.scheduler:
            logger.error("[FactoryScheduler] Scheduler not available")
            return False
        
        if not self.factory_hub:
            logger.error("[FactoryScheduler] Factory Hub not available")
            return False
        
        try:
            self.scheduler.add_job(
                func=self._generate_daily_report_job,
                trigger=CronTrigger(
                    hour=hour,
                    minute=minute,
                    timezone=timezone_str
                ),
                id="daily_report",
                name="Daily Business Report",
                replace_existing=True
            )
            
            logger.info(
                f"[FactoryScheduler] Daily report scheduled: "
                f"Every day at {hour:02d}:{minute:02d} ({timezone_str})"
            )
            return True
            
        except Exception as e:
            logger.error(f"[FactoryScheduler] Failed to schedule daily report: {e}")
            return False
    
    def _generate_weekly_report_job(self):
        """
        週次レポート生成ジョブ（内部メソッド）
        """
        try:
            logger.info("[FactoryScheduler] Executing weekly report job...")
            
            if not self.factory_hub:
                logger.error("[FactoryScheduler] Factory Hub not available")
                return
            
            result = self.factory_hub.generate_weekly_report(send_notification=True)
            
            if result.get("status") == "ok":
                logger.info("[FactoryScheduler] Weekly report generated and sent successfully")
            else:
                logger.error(f"[FactoryScheduler] Weekly report generation failed: {result.get('message')}")
                
        except Exception as e:
            logger.error(f"[FactoryScheduler] Weekly report job error: {e}", exc_info=True)
    
    def _generate_daily_report_job(self):
        """
        日次レポート生成ジョブ（内部メソッド、将来の拡張用）
        """
        # 将来的に日次レポートを実装する場合のプレースホルダー
        logger.info("[FactoryScheduler] Daily report job (not implemented yet)")
    
    def schedule_loop_heal_auto(
        self,
        interval_seconds: int = 60,
        max_iterations: int = 1,
        skip_tests: bool = True
    ) -> bool:
        """
        LoopHeal（PDCA）を自動実行スケジュールに登録（自律ループモード）
        
        Parameters
        ----------
        interval_seconds : int
            実行間隔（秒、デフォルト: 60）
        max_iterations : int
            各実行の最大反復回数（デフォルト: 1）
        skip_tests : bool
            テスト実行をスキップする（デフォルト: True、デバッグ用）
        
        Returns
        -------
        bool
            登録成功したかどうか
        """
        if not self.scheduler:
            logger.error("[FactoryScheduler] Scheduler not available")
            return False
        
        if not self.factory_hub:
            logger.error("[FactoryScheduler] Factory Hub not available")
            return False
        
        try:
            # 既存のジョブが存在する場合は削除
            try:
                self.scheduler.remove_job("loop_heal_auto")
                logger.info("[FactoryScheduler] Removed existing loop_heal_auto job")
            except Exception:
                pass  # ジョブが存在しない場合は無視
            
            # LoopHeal自動実行ジョブを登録
            self.scheduler.add_job(
                func=self._run_loop_heal_job,
                trigger=IntervalTrigger(seconds=interval_seconds),
                id="loop_heal_auto",
                name=f"Auto LoopHeal (PDCA) - {interval_seconds}s interval",
                kwargs={
                    "max_iterations": max_iterations,
                    "skip_tests": skip_tests
                },
                replace_existing=True
            )
            
            logger.info(
                f"[FactoryScheduler] LoopHeal auto-execution scheduled: "
                f"Every {interval_seconds} seconds (max_iterations={max_iterations}, skip_tests={skip_tests})"
            )
            print(
                f"[FactoryScheduler] ✅ LoopHeal自律ループ開始: "
                f"毎{interval_seconds}秒実行 (max_iterations={max_iterations})"
            )
            return True
            
        except Exception as e:
            error_msg = str(e)
            logger.error(f"[FactoryScheduler] Failed to schedule LoopHeal auto-execution: {error_msg}", exc_info=True)
            print(f"[FactoryScheduler] ❌ スケジュール登録失敗: {error_msg}")
            # エラー詳細を返すために例外を再発生させる（呼び出し元で処理）
            raise Exception(f"Failed to schedule LoopHeal auto-execution: {error_msg}") from e
    
    def _run_loop_heal_job(self, max_iterations: int = 1, skip_tests: bool = True):
        """
        LoopHeal実行ジョブ（内部メソッド）
        
        Parameters
        ----------
        max_iterations : int
            最大反復回数
        skip_tests : bool
            テスト実行をスキップする
        """
        try:
            logger.info(f"[FactoryScheduler] Executing LoopHeal job (max_iterations={max_iterations}, skip_tests={skip_tests})...")
            
            if not self.factory_hub:
                logger.error("[FactoryScheduler] Factory Hub not available")
                return
            
            # バックグラウンドでLoopHealを実行（ジョブIDは取得しない）
            job_id = self.factory_hub.run_loop_heal_background(
                test_patterns=None,
                max_iterations=max_iterations,
                skip_tests=skip_tests
            )
            
            logger.info(f"[FactoryScheduler] LoopHeal job submitted: {job_id}")
            
        except Exception as e:
            logger.error(f"[FactoryScheduler] LoopHeal job error: {e}", exc_info=True)
    
    def schedule_log_rotation(
        self,
        hour: int = 3,
        minute: int = 0,
        timezone_str: str = "UTC"
    ) -> bool:
        """
        ログローテーションを定期実行に登録
        
        Parameters
        ----------
        hour : int
            実行時刻（時、デフォルト: 3 = 深夜3時）
        minute : int
            実行時刻（分、デフォルト: 0）
        timezone_str : str
            タイムゾーン（デフォルト: "UTC"）
        
        Returns
        -------
        bool
            登録成功したかどうか
        """
        if not self.scheduler:
            logger.error("[FactoryScheduler] Scheduler not available")
            return False
        
        if not self.factory_hub:
            logger.error("[FactoryScheduler] Factory Hub not available")
            return False
        
        try:
            # 既存のジョブが存在する場合は削除
            try:
                self.scheduler.remove_job("log_rotation")
                logger.info("[FactoryScheduler] Removed existing log_rotation job")
            except Exception:
                pass  # ジョブが存在しない場合は無視
            
            # ログローテーションジョブを登録（毎日実行）
            self.scheduler.add_job(
                func=self._run_log_rotation_job,
                trigger=CronTrigger(
                    hour=hour,
                    minute=minute,
                    timezone=timezone_str
                ),
                id="log_rotation",
                name=f"Daily Log Rotation - {hour:02d}:{minute:02d} ({timezone_str})",
                replace_existing=True
            )
            
            logger.info(
                f"[FactoryScheduler] Log rotation scheduled: "
                f"Every day at {hour:02d}:{minute:02d} ({timezone_str})"
            )
            print(
                f"[FactoryScheduler] ✅ ログローテーション登録完了: "
                f"毎日 {hour:02d}:{minute:02d} 実行"
            )
            return True
            
        except Exception as e:
            logger.error(f"[FactoryScheduler] Failed to schedule log rotation: {e}", exc_info=True)
            return False
    
    def _run_log_rotation_job(self):
        """
        ログローテーション実行ジョブ（内部メソッド）
        """
        try:
            logger.info("[FactoryScheduler] Executing log rotation job...")
            
            if not self.factory_hub:
                logger.error("[FactoryScheduler] Factory Hub not available")
                return
            
            result = self.factory_hub.rotate_logs()
            
            if result.get("status") == "ok":
                compressed_count = len(result.get("compressed_files", []))
                moved_count = len(result.get("moved_files", []))
                logger.info(
                    f"[FactoryScheduler] Log rotation completed: "
                    f"compressed={compressed_count}, moved={moved_count}"
                )
            else:
                logger.error(f"[FactoryScheduler] Log rotation failed: {result.get('errors', [])}")
                
        except Exception as e:
            logger.error(f"[FactoryScheduler] Log rotation job error: {e}", exc_info=True)
    
    def get_scheduled_jobs(self) -> list:
        """
        登録されているジョブの一覧を取得
        
        Returns
        -------
        list
            ジョブの一覧
        """
        if not self.scheduler:
            return []
        
        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
                "trigger": str(job.trigger)
            })
        
        return jobs
    
    def remove_job(self, job_id: str) -> bool:
        """
        ジョブを削除
        
        Parameters
        ----------
        job_id : str
            ジョブID
        
        Returns
        -------
        bool
            削除成功したかどうか
        """
        if not self.scheduler:
            return False
        
        try:
            self.scheduler.remove_job(job_id)
            logger.info(f"[FactoryScheduler] Job removed: {job_id}")
            return True
        except Exception as e:
            logger.error(f"[FactoryScheduler] Failed to remove job: {e}")
            return False
    
    def shutdown(self):
        """
        スケジューラーを停止
        """
        if self.scheduler:
            self.scheduler.shutdown()
            logger.info("[FactoryScheduler] Scheduler shut down")
    
    def __del__(self):
        """デストラクタ"""
        self.shutdown()

