"""
exploration_mode.py
ExplorationModeManager - 探索モード管理システム

Safe / Aggressive / Hybrid モードの切り替えとパラメータ管理
"""
from __future__ import annotations

import logging
import json
from pathlib import Path
from typing import Dict, Any, Literal, Optional, List
from datetime import datetime, timezone, timedelta

logger = logging.getLogger("exploration_mode")


ExplorationMode = Literal["safe", "aggressive", "hybrid"]


class ExplorationModeManager:
    """
    探索モード管理システム
    
    Safe（安定重視）/ Aggressive（成長重視）/ Hybrid（自動切替）モードを管理
    """
    
    # ガードレール設定（安全制限）
    GUARDRAILS = {
        "threshold_limits": {
            "success_rate_threshold": {
                "min": 0.65,  # 最低閾値（これより緩くしない）
                "max": 0.90,  # 最高閾値（これより厳しくしない）
                "max_adjustment_per_tune": 0.10  # 1回の調整で動かせる最大幅（±10%）
            }
        },
        "adjustment_frequency": {
            "max_adjustments_per_day": 1,  # 1日あたりの最大調整回数（理由ごと）
            "cooldown_hours": 6  # 調整間のクールダウン（時間）
        },
        "rollback": {
            "evaluation_window": 5,  # 評価に使う判断回数（調整後のN回）
            "success_rate_degradation_threshold": -0.05,  # 成功率の悪化閾値（-5%）
            "healthy_rate_threshold": 0.6  # 健全率の最低ライン（60%）
        }
    }
    
    # モード別パラメータ定義
    MODE_PARAMETERS = {
        "safe": {
            "loop_heal": {
                "max_iterations": 2,
                "interval_seconds": 600,  # 10分
            },
            "batch_optimizer": {
                "learning_rate": 0.01,
                "exploration_rate": 0.1,
            },
            "watchdog": {
                "consecutive_failures_threshold": 5,
            },
            "elo_change_tolerance": -10.0,  # ELO低下許容度
        },
        "aggressive": {
            "loop_heal": {
                "max_iterations": 10,
                "interval_seconds": 180,  # 3分
            },
            "batch_optimizer": {
                "learning_rate": 0.1,
                "exploration_rate": 0.5,
            },
            "watchdog": {
                "consecutive_failures_threshold": 2,
            },
            "elo_change_tolerance": -50.0,  # ELO低下許容度
        },
        "hybrid": {
            # Hybrid は Safe をベースに、切替ロジックで調整
            "base_mode": "safe",
            "success_rate_threshold": 0.8,
            "elo_trend_window": 10,
            "stability_check_window": 5,
            "mode_switch_cooldown": 300,  # 5分
        }
    }
    
    def __init__(
        self,
        initial_mode: ExplorationMode = "safe",
        factory_hub: Any = None
    ):
        """
        Parameters
        ----------
        initial_mode : ExplorationMode
            初期モード（デフォルト: "safe"）
        factory_hub : Any
            FactoryHub インスタンス（Hybridモード切替時に使用）
        """
        self.current_mode: ExplorationMode = initial_mode
        self.factory_hub = factory_hub
        
        # モード履歴
        self.mode_history: list[Dict[str, Any]] = []
        
        # Hybrid モード用の状態
        self.hybrid_last_switch_time: datetime = datetime.now(timezone.utc)
        self.hybrid_effective_mode: ExplorationMode = "safe"  # Hybrid の実効モード
        self.hybrid_last_switch_reason: Optional[Dict[str, Any]] = None  # 最後の切替理由
        
        # 履歴保存先ディレクトリ
        if factory_hub and hasattr(factory_hub, 'base_dir'):
            self.history_dir = Path(factory_hub.base_dir) / "logs" / "exploration_mode"
            self.history_dir.mkdir(parents=True, exist_ok=True)
            self.history_file = self.history_dir / "history.jsonl"
            self.tuning_history_file = self.history_dir / "tuning_history.jsonl"
        else:
            self.history_dir = None
            self.history_file = None
            self.tuning_history_file = None
        
        logger.info(f"[ExplorationModeManager] Initialized with mode: {initial_mode}")
    
    def get_mode_parameters(self, mode: Optional[ExplorationMode] = None) -> Dict[str, Any]:
        """
        モードのパラメータを取得
        
        Parameters
        ----------
        mode : Optional[ExplorationMode]
            モード（Noneの場合は現在のモード）
        
        Returns
        -------
        Dict[str, Any]
            モードパラメータ
        """
        if mode is None:
            mode = self.current_mode
        
        if mode == "hybrid":
            # Hybrid の場合は実効モードのパラメータを返す
            effective_mode = self.hybrid_effective_mode
            return self.MODE_PARAMETERS[effective_mode].copy()
        
        return self.MODE_PARAMETERS[mode].copy()
    
    def set_mode(
        self,
        mode: ExplorationMode,
        apply_immediately: bool = True
    ) -> Dict[str, Any]:
        """
        モードを変更
        
        Parameters
        ----------
        mode : ExplorationMode
            設定するモード
        apply_immediately : bool
            即座に適用するか（デフォルト: True）
        
        Returns
        -------
        Dict[str, Any]
            変更結果
        """
        if mode not in ["safe", "aggressive", "hybrid"]:
            return {
                "status": "error",
                "message": f"Invalid mode: {mode}"
            }
        
        old_mode = self.current_mode
        self.current_mode = mode
        
        # Hybrid モードの場合、実効モードをリセット
        if mode == "hybrid":
            self.hybrid_effective_mode = "safe"
            self.hybrid_last_switch_time = datetime.now(timezone.utc)
        
        # 履歴に記録
        changed_at = datetime.now(timezone.utc)
        switch_entry = {
            "mode": mode,
            "previous_mode": old_mode,
            "changed_at": changed_at.isoformat(),
            "applied": apply_immediately
        }
        self.mode_history.append(switch_entry)
        
        # 履歴をJSONLに保存
        self._save_mode_switch_history(
            timestamp=changed_at,
            mode=mode,
            effective_mode=mode,  # Safe/Aggressiveの場合はmodeと同じ
            previous_effective_mode=old_mode,
            switch_reason=None,  # 手動切替の場合は理由なし
            metrics_before=None  # 手動切替の場合はメトリクスなし
        )
        
        logger.info(f"[ExplorationModeManager] Mode changed: {old_mode} → {mode}")
        
        # 即座に適用
        if apply_immediately and self.factory_hub:
            try:
                self._apply_mode_parameters(mode)
            except Exception as e:
                logger.error(f"[ExplorationModeManager] Failed to apply mode: {e}", exc_info=True)
        
        return {
            "status": "ok",
            "mode": mode,
            "previous_mode": old_mode,
            "parameters": self.get_mode_parameters(mode),
            "changed_at": changed_at.isoformat()
        }
    
    def _apply_mode_parameters(self, mode: ExplorationMode):
        """
        モードパラメータを各コンポーネントに適用
        
        Parameters
        ----------
        mode : ExplorationMode
            適用するモード
        """
        params = self.get_mode_parameters(mode)
        
        # WatchDog パラメータ適用
        if "watchdog" in params and self.factory_hub:
            watchdog = self.factory_hub.get_watchdog_mini()
            if watchdog:
                threshold = params["watchdog"].get("consecutive_failures_threshold")
                if threshold:
                    watchdog.consecutive_failures_threshold = threshold
                    logger.debug(f"[ExplorationModeManager] WatchDog threshold set to {threshold}")
        
        # BatchOptimizer パラメータ適用
        if "batch_optimizer" in params and self.factory_hub:
            batch_system = self.factory_hub.get_batch_system()
            if batch_system and hasattr(batch_system, "optimizer"):
                optimizer = batch_system.optimizer
                if hasattr(optimizer, "learning_rate"):
                    optimizer.learning_rate = params["batch_optimizer"].get("learning_rate", 0.01)
                if hasattr(optimizer, "exploration_rate"):
                    optimizer.exploration_rate = params["batch_optimizer"].get("exploration_rate", 0.1)
                logger.debug(f"[ExplorationModeManager] BatchOptimizer parameters applied")
        
        # LoopHeal パラメータは Scheduler 経由で適用
        # （次回のスケジュール実行時に反映される）
    
    def get_status(self) -> Dict[str, Any]:
        """
        現在の状態を取得
        
        Returns
        -------
        Dict[str, Any]
            状態情報
        """
        params = self.get_mode_parameters()
        
        status = {
            "current_mode": self.current_mode,
            "parameters": params,
            "mode_history": self.mode_history[-10:],  # 直近10件
            "checked_at": datetime.now(timezone.utc).isoformat()
        }
        
        if self.current_mode == "hybrid":
            # クールダウン残り時間を計算
            now = datetime.now(timezone.utc)
            elapsed = (now - self.hybrid_last_switch_time).total_seconds()
            cooldown = self.MODE_PARAMETERS["hybrid"]["mode_switch_cooldown"]
            cooldown_remaining = max(0, cooldown - elapsed)
            
            status["hybrid"] = {
                "effective_mode": self.hybrid_effective_mode,
                "last_switch_time": self.hybrid_last_switch_time.isoformat(),
                "cooldown_remaining_seconds": cooldown_remaining,
                "switch_reason": self.hybrid_last_switch_reason  # 切替理由の詳細
            }
        
        return status
    
    def get_loop_heal_config(self) -> Dict[str, Any]:
        """
        LoopHeal用の設定を取得
        
        Returns
        -------
        Dict[str, Any]
            LoopHeal設定
        """
        params = self.get_mode_parameters()
        loop_heal_params = params.get("loop_heal", {})
        
        return {
            "max_iterations": loop_heal_params.get("max_iterations", 3),
            "interval_seconds": loop_heal_params.get("interval_seconds", 300)
        }
    
    def get_batch_optimizer_config(self) -> Dict[str, Any]:
        """
        BatchOptimizer用の設定を取得
        
        Returns
        -------
        Dict[str, Any]
            BatchOptimizer設定
        """
        params = self.get_mode_parameters()
        batch_params = params.get("batch_optimizer", {})
        
        return {
            "learning_rate": batch_params.get("learning_rate", 0.01),
            "exploration_rate": batch_params.get("exploration_rate", 0.1)
        }
    
    def get_watchdog_config(self) -> Dict[str, Any]:
        """
        WatchDog用の設定を取得
        
        Returns
        -------
        Dict[str, Any]
            WatchDog設定
        """
        params = self.get_mode_parameters()
        watchdog_params = params.get("watchdog", {})
        
        return {
            "consecutive_failures_threshold": watchdog_params.get("consecutive_failures_threshold", 3)
        }
    
    def evaluate_and_switch(self) -> Optional[Dict[str, Any]]:
        """
        Hybrid モードの場合、状況を評価して実効モードを切り替える
        
        Returns
        -------
        Optional[Dict[str, Any]]
            切替が発生した場合、切替結果（発生しなかった場合はNone）
        """
        if self.current_mode != "hybrid":
            return None  # Hybrid モードでない場合は何もしない
        
        try:
            # クールダウン確認
            now = datetime.now(timezone.utc)
            elapsed = (now - self.hybrid_last_switch_time).total_seconds()
            cooldown = self.MODE_PARAMETERS["hybrid"]["mode_switch_cooldown"]
            
            if elapsed < cooldown:
                return None  # クールダウン中
            
            # メトリクスを収集
            metrics = self._collect_metrics()
            if not metrics:
                return None  # メトリクス取得失敗
            
            # 切替判定
            new_effective_mode = self._determine_effective_mode(metrics)
            
            if new_effective_mode != self.hybrid_effective_mode:
                # 切替実行
                old_effective = self.hybrid_effective_mode
                self.hybrid_effective_mode = new_effective_mode
                self.hybrid_last_switch_time = now
                
                # 切替理由を保存（人語化用の詳細情報）
                reason_list = metrics.get("switch_reason_list", [])
                switch_reason_detail = {}
                
                if "low_success_rate" in reason_list:
                    switch_reason_detail["low_success_rate"] = {
                        "value": metrics.get("mean_success", 0.0),
                        "threshold": self.MODE_PARAMETERS["hybrid"]["success_rate_threshold"]
                    }
                
                if "low_stability" in reason_list:
                    switch_reason_detail["low_stability"] = {
                        "value": metrics.get("stability_score", 1.0),
                        "threshold": 0.6  # Safe切替の閾値
                    }
                
                if "high_performance" in reason_list:
                    switch_reason_detail["high_performance"] = {
                        "mean_success": metrics.get("mean_success", 0.0),
                        "stability_score": metrics.get("stability_score", 1.0),
                        "stability_factor": metrics.get("stability_factor", 1.0)
                    }
                
                self.hybrid_last_switch_reason = {
                    "raw_reason": metrics.get("switch_reason", "unknown"),
                    "reason_list": reason_list,
                    "details": switch_reason_detail
                }
                
                # パラメータ適用
                self._apply_mode_parameters("hybrid")
                
                logger.info(
                    f"[ExplorationModeManager] Hybrid mode switched: "
                    f"{old_effective} → {new_effective_mode} "
                    f"(success_rate={metrics.get('mean_success', 0):.2f}, "
                    f"stability={metrics.get('stability_score', 0):.2f})"
                )
                
                # 切替履歴に記録（effective_modeも含める）
                switch_entry = {
                    "mode": "hybrid",  # 現在のモードはhybrid
                    "previous_mode": old_effective,
                    "new_mode": new_effective_mode,
                    "effective_mode": new_effective_mode,  # Hybrid切替後のeffective_mode
                    "changed_at": now.isoformat(),
                    "reason": metrics.get("switch_reason", "unknown"),
                    "reason_details": switch_reason_detail
                }
                self.mode_history.append(switch_entry)
                
                # 履歴をJSONLに保存
                self._save_mode_switch_history(
                    timestamp=now,
                    mode="hybrid",
                    effective_mode=new_effective_mode,
                    previous_effective_mode=old_effective,
                    switch_reason=switch_reason_detail,
                    metrics_before=metrics
                )
                
                return {
                    "status": "switched",
                    "previous_mode": old_effective,
                    "new_mode": new_effective_mode,
                    "reason": metrics.get("switch_reason", "unknown"),
                    "reason_details": switch_reason_detail,
                    "metrics": metrics,
                    "switched_at": now.isoformat()
                }
            
            return None  # 切替不要
            
        except Exception as e:
            logger.error(f"[ExplorationModeManager] Hybrid evaluation failed: {e}", exc_info=True)
            return None
    
    def _collect_metrics(self) -> Optional[Dict[str, Any]]:
        """
        切替判定に必要なメトリクスを収集
        
        Returns
        -------
        Optional[Dict[str, Any]]
            メトリクス（取得失敗時はNone）
        """
        if not self.factory_hub:
            return None
        
        metrics = {}
        
        try:
            # BatchOptimizer から成功率を取得
            batch_system = self.factory_hub.get_batch_system()
            if batch_system and hasattr(batch_system, "optimizer"):
                optimizer = batch_system.optimizer
                if hasattr(optimizer, "state"):
                    state = optimizer.state
                    metrics["mean_success"] = getattr(state, "mean_success", 0.0)
                    metrics["stability_factor"] = getattr(state, "stability_factor", 1.0)
        except Exception as e:
            logger.debug(f"[ExplorationModeManager] Failed to get BatchOptimizer metrics: {e}")
        
        try:
            # WatchDog から安定性を取得
            watchdog = self.factory_hub.get_watchdog_mini()
            if watchdog:
                status = watchdog.get_status()
                # 最近のチェック結果から安定性を計算
                recent_checks = status.get("recent_checks", [])
                if recent_checks:
                    healthy_count = sum(
                        1 for check in recent_checks[-5:]
                        if check.get("overall_status") == "healthy"
                    )
                    metrics["stability_score"] = healthy_count / min(len(recent_checks), 5)
                else:
                    metrics["stability_score"] = 1.0  # チェック履歴がない場合は安全側
        except Exception as e:
            logger.debug(f"[ExplorationModeManager] Failed to get WatchDog metrics: {e}")
            metrics["stability_score"] = 1.0  # 取得失敗時は安全側
        
        return metrics if metrics else None
    
    def _determine_effective_mode(
        self,
        metrics: Dict[str, Any]
    ) -> ExplorationMode:
        """
        メトリクスから実効モードを決定
        
        Parameters
        ----------
        metrics : Dict[str, Any]
            メトリクス
        
        Returns
        -------
        ExplorationMode
            実効モード（"safe" または "aggressive"）
        """
        mean_success = metrics.get("mean_success", 0.0)
        stability_score = metrics.get("stability_score", 1.0)
        stability_factor = metrics.get("stability_factor", 1.0)
        
        hybrid_config = self.MODE_PARAMETERS["hybrid"]
        success_threshold = hybrid_config.get("success_rate_threshold", 0.8)
        
        # Safe に切替える条件をチェック（複数条件を記録）
        reasons = []
        
        if mean_success < success_threshold:
            reasons.append("low_success_rate")
        
        if stability_score < 0.6:  # 60%以下のチェックが正常
            reasons.append("low_stability")
        
        if reasons:
            # Safe に切替
            metrics["switch_reason_list"] = reasons
            metrics["switch_reason"] = " + ".join(reasons)
            return "safe"
        
        # Aggressive に切替える条件
        # 1. 成功率が閾値以上
        # 2. 安定性スコアが高い（0.9以上）
        # 3. 安定係数が高い（1.0に近い）
        if mean_success >= success_threshold and stability_score >= 0.9 and stability_factor >= 0.9:
            metrics["switch_reason_list"] = ["high_performance"]
            metrics["switch_reason"] = (
                f"high_performance (success={mean_success:.2f}, "
                f"stability={stability_score:.2f}, factor={stability_factor:.2f})"
            )
            return "aggressive"
        
        # デフォルトは現在の実効モードを維持
        metrics["switch_reason"] = "no_change_needed"
        return self.hybrid_effective_mode
    
    def _save_mode_switch_history(
        self,
        timestamp: datetime,
        mode: ExplorationMode,
        effective_mode: ExplorationMode,
        previous_effective_mode: ExplorationMode,
        switch_reason: Optional[Dict[str, Any]],
        metrics_before: Optional[Dict[str, Any]]
    ):
        """
        モード切替履歴をJSONLファイルに保存
        
        Parameters
        ----------
        timestamp : datetime
            切替時刻
        mode : ExplorationMode
            現在のモード
        effective_mode : ExplorationMode
            実効モード（Hybridの場合はsafe/aggressive）
        previous_effective_mode : ExplorationMode
            前の実効モード
        switch_reason : Optional[Dict[str, Any]]
            切替理由の詳細
        metrics_before : Optional[Dict[str, Any]]
            切替前のメトリクス
        """
        if not self.history_file:
            return  # 履歴保存先が設定されていない場合はスキップ
        
        try:
            # 履歴レコードを構築
            history_record = {
                "timestamp": timestamp.isoformat(),
                "mode": mode,
                "effective_mode": effective_mode,
                "previous_effective_mode": previous_effective_mode,
                "switch_reason": switch_reason or {},
                "metrics_before": metrics_before or {},
                "metrics_after": None  # 後から更新される
            }
            
            # JSONL形式で追記
            with open(self.history_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(history_record, ensure_ascii=False) + "\n")
            
            logger.debug(
                f"[ExplorationModeManager] Mode switch history saved: "
                f"{previous_effective_mode} → {effective_mode} ({mode})"
            )
            
        except Exception as e:
            logger.error(
                f"[ExplorationModeManager] Failed to save mode switch history: {e}",
                exc_info=True
            )
    
    def update_after_metrics(
        self,
        switch_timestamp: datetime,
        metrics_after: Dict[str, Any]
    ) -> bool:
        """
        切替後のメトリクスを更新（後評価用）
        
        Parameters
        ----------
        switch_timestamp : datetime
            切替時刻（更新対象の履歴を特定）
        metrics_after : Dict[str, Any]
            切替後のメトリクス
        
        Returns
        -------
        bool
            更新成功した場合True
        """
        if not self.history_file or not self.history_file.exists():
            return False
        
        try:
            # JSONLファイルを読み込み
            records = []
            target_timestamp_str = switch_timestamp.isoformat()
            # タイムスタンプの比較用（末尾のマイクロ秒やタイムゾーンの違いに対応）
            target_ts_normalized = target_timestamp_str.replace("+00:00", "Z").split(".")[0]  # 秒まで
            updated = False
            
            with open(self.history_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        record = json.loads(line)
                        records.append(record)
                        
                        # 該当する履歴を更新（timestampの一致を確認、未更新のもののみ）
                        record_ts = record.get("timestamp", "")
                        record_ts_normalized = record_ts.replace("+00:00", "Z").split(".")[0]  # 秒まで
                        
                        if record_ts_normalized == target_ts_normalized and record.get("metrics_after") is None:
                            record["metrics_after"] = metrics_after
                            updated = True
                            logger.debug(
                                f"[ExplorationModeManager] Found matching history record: "
                                f"{record.get('effective_mode')} (timestamp: {record_ts})"
                            )
            
            # 更新があった場合はファイルに書き戻し
            if updated:
                with open(self.history_file, "w", encoding="utf-8") as f:
                    for record in records:
                        f.write(json.dumps(record, ensure_ascii=False) + "\n")
                
                logger.debug(
                    f"[ExplorationModeManager] After metrics updated for switch at {target_timestamp_str}"
                )
            
            return updated
            
        except Exception as e:
            logger.error(
                f"[ExplorationModeManager] Failed to update after metrics: {e}",
                exc_info=True
            )
            return False
    
    def get_persona_performance_summary(self, limit: Optional[int] = None) -> Dict[str, Any]:
        """
        人格別のパフォーマンスサマリを計算
        
        Parameters
        ----------
        limit : Optional[int]
            集計対象の履歴件数上限（Noneの場合は全て）
        
        Returns
        -------
        Dict[str, Any]
            人格別パフォーマンスサマリ
        """
        if not self.history_file or not self.history_file.exists():
            return {
                "status": "no_data",
                "message": "History file not found",
                "summary": {}
            }
        
        try:
            # JSONLファイルを読み込み
            records = []
            with open(self.history_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        try:
                            record = json.loads(line)
                            # metrics_afterが設定されているもののみ集計対象
                            if record.get("metrics_after") is not None:
                                records.append(record)
                        except json.JSONDecodeError:
                            continue
            
            # 件数制限
            if limit:
                records = records[-limit:]
            
            if not records:
                return {
                    "status": "no_data",
                    "message": "No records with metrics_after found",
                    "summary": {}
                }
            
            # 人格別に集計
            safe_records = [r for r in records if r.get("effective_mode") == "safe"]
            aggressive_records = [r for r in records if r.get("effective_mode") == "aggressive"]
            
            def calculate_summary(records_list: List[Dict[str, Any]], mode_name: str) -> Dict[str, Any]:
                """集計処理"""
                if not records_list:
                    return {
                        "mode": mode_name,
                        "count": 0,
                        "message": "No records"
                    }
                
                metrics_list = [r.get("metrics_after", {}) for r in records_list]
                
                # success_rate
                success_rates = [
                    m.get("success_rate", 0.0) for m in metrics_list
                    if m.get("success_rate") is not None
                ]
                avg_success_rate = sum(success_rates) / len(success_rates) if success_rates else 0.0
                
                # elo_delta
                elo_deltas = [
                    m.get("elo_delta", 0.0) for m in metrics_list
                    if m.get("elo_delta") is not None
                ]
                avg_elo_delta = sum(elo_deltas) / len(elo_deltas) if elo_deltas else 0.0
                total_elo_delta = sum(elo_deltas)
                
                # improvements_applied
                improvements = [
                    m.get("improvements_applied", 0) for m in metrics_list
                    if m.get("improvements_applied") is not None
                ]
                avg_improvements = sum(improvements) / len(improvements) if improvements else 0.0
                total_improvements = sum(improvements)
                
                # overall_status
                statuses = [m.get("overall_status", "unknown") for m in metrics_list]
                healthy_count = sum(1 for s in statuses if s == "healthy")
                healthy_rate = healthy_count / len(statuses) if statuses else 0.0
                
                # execution_time
                exec_times = [
                    m.get("execution_time_ms", 0) for m in metrics_list
                    if m.get("execution_time_ms") is not None
                ]
                avg_execution_time_ms = sum(exec_times) / len(exec_times) if exec_times else 0.0
                
                # 成功率の改善（metrics_before vs metrics_after）
                success_improvements = []
                for record in records_list:
                    before = record.get("metrics_before", {})
                    after = record.get("metrics_after", {})
                    before_success = before.get("mean_success", 0.0) or before.get("success_rate", 0.0)
                    after_success = after.get("success_rate", 0.0)
                    if before_success is not None and after_success is not None:
                        success_improvements.append(after_success - before_success)
                
                avg_success_improvement = (
                    sum(success_improvements) / len(success_improvements)
                    if success_improvements else 0.0
                )
                
                return {
                    "mode": mode_name,
                    "count": len(records_list),
                    "avg_success_rate": round(avg_success_rate, 3),
                    "avg_elo_delta": round(avg_elo_delta, 2),
                    "total_elo_delta": round(total_elo_delta, 2),
                    "avg_improvements": round(avg_improvements, 2),
                    "total_improvements": int(total_improvements),
                    "healthy_rate": round(healthy_rate, 3),
                    "avg_execution_time_ms": round(avg_execution_time_ms, 1),
                    "avg_success_improvement": round(avg_success_improvement, 3),
                    "success_improvement_count": len(success_improvements)
                }
            
            safe_summary = calculate_summary(safe_records, "safe")
            aggressive_summary = calculate_summary(aggressive_records, "aggressive")
            
            # 全体サマリ
            total_records = len(records)
            all_summary = calculate_summary(records, "all")
            
            return {
                "status": "ok",
                "total_records_analyzed": total_records,
                "safe": safe_summary,
                "aggressive": aggressive_summary,
                "all": all_summary,
                "analyzed_at": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(
                f"[ExplorationModeManager] Failed to calculate persona performance summary: {e}",
                exc_info=True
            )
            return {
                "status": "error",
                "message": str(e),
                "summary": {}
            }
    
    def get_switch_reason_analysis(self, limit: Optional[int] = None) -> Dict[str, Any]:
        """
        switch_reason別の正答率分析
        
        Parameters
        ----------
        limit : Optional[int]
            集計対象の履歴件数上限（Noneの場合は全て）
        
        Returns
        -------
        Dict[str, Any]
            switch_reason別分析結果
        """
        if not self.history_file or not self.history_file.exists():
            return {
                "status": "no_data",
                "message": "History file not found",
                "analysis": {}
            }
        
        try:
            # JSONLファイルを読み込み
            records = []
            with open(self.history_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        try:
                            record = json.loads(line)
                            # metrics_afterが設定されているもののみ分析対象
                            if record.get("metrics_after") is not None:
                                records.append(record)
                        except json.JSONDecodeError:
                            continue
            
            # 件数制限
            if limit:
                records = records[-limit:]
            
            if not records:
                return {
                    "status": "no_data",
                    "message": "No records with metrics_after found",
                    "analysis": {}
                }
            
            # switch_reason別に分類
            reason_stats: Dict[str, Dict[str, Any]] = {}
            
            for record in records:
                switch_reason = record.get("switch_reason", {})
                details = switch_reason.get("details", {})
                
                # 各理由キーを抽出
                reason_keys = list(details.keys())
                
                # 理由がない場合はスキップ
                if not reason_keys:
                    continue
                
                metrics_before = record.get("metrics_before", {})
                metrics_after = record.get("metrics_after", {})
                effective_mode = record.get("effective_mode", "unknown")
                
                # 各理由キーごとに統計を追加
                for reason_key in reason_keys:
                    if reason_key not in reason_stats:
                        reason_stats[reason_key] = {
                            "reason_key": reason_key,
                            "count": 0,
                            "target_mode": [],  # 切替先モード
                            "success_rates_after": [],
                            "elo_deltas": [],
                            "success_improvements": [],  # before -> after の改善
                            "healthy_count": 0,
                            "total_count": 0
                        }
                    
                    stats = reason_stats[reason_key]
                    stats["count"] += 1
                    stats["target_mode"].append(effective_mode)
                    
                    # 切替後の成功率
                    after_success = metrics_after.get("success_rate", 0.0)
                    if after_success is not None:
                        stats["success_rates_after"].append(after_success)
                    
                    # ELO変動
                    elo_delta = metrics_after.get("elo_delta", 0.0)
                    if elo_delta is not None:
                        stats["elo_deltas"].append(elo_delta)
                    
                    # 成功率の改善（before -> after）
                    before_success = (
                        metrics_before.get("mean_success", 0.0) or
                        metrics_before.get("success_rate", 0.0)
                    )
                    if before_success is not None and after_success is not None:
                        improvement = after_success - before_success
                        stats["success_improvements"].append(improvement)
                    
                    # 健全性
                    overall_status = metrics_after.get("overall_status", "unknown")
                    stats["total_count"] += 1
                    if overall_status == "healthy":
                        stats["healthy_count"] += 1
            
            # 集計結果を計算
            analysis_results = {}
            
            for reason_key, stats in reason_stats.items():
                if stats["count"] == 0:
                    continue
                
                # 平均値を計算
                avg_success_after = (
                    sum(stats["success_rates_after"]) / len(stats["success_rates_after"])
                    if stats["success_rates_after"] else 0.0
                )
                
                avg_elo_delta = (
                    sum(stats["elo_deltas"]) / len(stats["elo_deltas"])
                    if stats["elo_deltas"] else 0.0
                )
                
                avg_improvement = (
                    sum(stats["success_improvements"]) / len(stats["success_improvements"])
                    if stats["success_improvements"] else 0.0
                )
                
                healthy_rate = (
                    stats["healthy_count"] / stats["total_count"]
                    if stats["total_count"] > 0 else 0.0
                )
                
                # 切替先モードの内訳
                target_mode_count = {}
                for mode in stats["target_mode"]:
                    target_mode_count[mode] = target_mode_count.get(mode, 0) + 1
                
                # 判定：この理由は「当たった」か？
                # 改善がプラス かつ 健全性が高い → 当たった
                hit = avg_improvement > 0.0 and healthy_rate >= 0.7
                
                analysis_results[reason_key] = {
                    "reason_key": reason_key,
                    "count": stats["count"],
                    "avg_success_rate_after": round(avg_success_after, 3),
                    "avg_elo_delta": round(avg_elo_delta, 2),
                    "avg_success_improvement": round(avg_improvement, 3),
                    "healthy_rate": round(healthy_rate, 3),
                    "target_mode_distribution": target_mode_count,
                    "is_accurate": hit,  # この理由は当たったか
                    "accuracy_score": round(
                        (avg_improvement * 0.5 + healthy_rate * 0.5), 3
                    )  # 簡易的な精度スコア
                }
            
            # 精度スコアでソート（高い順）
            sorted_results = sorted(
                analysis_results.items(),
                key=lambda x: x[1]["accuracy_score"],
                reverse=True
            )
            
            return {
                "status": "ok",
                "total_records_analyzed": len(records),
                "reasons_analyzed": len(analysis_results),
                "analysis": {k: v for k, v in sorted_results},
                "analyzed_at": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(
                f"[ExplorationModeManager] Failed to analyze switch reasons: {e}",
                exc_info=True
            )
            return {
                "status": "error",
                "message": str(e),
                "analysis": {}
            }
    
    def auto_tune_thresholds(self, adjustment_rate: float = 0.1) -> Dict[str, Any]:
        """
        判断理由の精度に基づいて閾値を自動調整
        
        Parameters
        ----------
        adjustment_rate : float
            調整率（デフォルト: 0.1 = 10%）
        
        Returns
        -------
        Dict[str, Any]
            調整結果
        """
        try:
            # switch_reason分析を取得
            analysis_result = self.get_switch_reason_analysis(limit=None)
            
            if analysis_result.get("status") != "ok":
                return {
                    "status": "error",
                    "message": "Cannot get switch reason analysis",
                    "adjustments": []
                }
            
            analysis = analysis_result.get("analysis", {})
            if not analysis:
                return {
                    "status": "no_data",
                    "message": "No analysis data available",
                    "adjustments": []
                }
            
            adjustments = []
            hybrid_config = self.MODE_PARAMETERS.get("hybrid", {})
            
            # 各判断理由の精度に基づいて調整
            for reason_key, stats in analysis.items():
                accuracy_score = stats.get("accuracy_score", 0.5)
                count = stats.get("count", 0)
                
                # 判断回数が少ない場合は調整しない（統計的信頼性が低い）
                if count < 2:
                    continue
                
                adjustment = {
                    "reason_key": reason_key,
                    "accuracy_score": accuracy_score,
                    "count": count,
                    "adjustment_applied": False
                }
                
                # 精度スコア < 0.6 → 閾値を緩める（判断が厳しすぎる可能性）
                if accuracy_score < 0.6:
                    if reason_key == "low_success_rate":
                        # success_rate_threshold を緩める（+5-10%）
                        current_threshold = hybrid_config.get("success_rate_threshold", 0.8)
                        
                        # Guardrail①：調整幅の制限
                        guardrail = self.GUARDRAILS["threshold_limits"]["success_rate_threshold"]
                        max_adjustment = guardrail.get("max_adjustment_per_tune", 0.10)
                        adjustment_amount = min(
                            adjustment_rate * current_threshold,
                            max_adjustment * current_threshold  # 最大調整幅で制限
                        )
                        proposed_threshold = current_threshold + adjustment_amount
                        
                        # Guardrail①：上下限の制限
                        min_threshold = guardrail.get("min", 0.65)
                        max_threshold = guardrail.get("max", 0.90)
                        new_threshold = min(max(proposed_threshold, min_threshold), max_threshold)
                        
                        # 調整が有効な範囲内か確認
                        if new_threshold > current_threshold and new_threshold <= max_threshold:
                            # Guardrail②：調整頻度・時間制限の確認
                            frequency_check = self._check_adjustment_frequency(reason_key)
                            
                            if frequency_check["allowed"]:
                                self.MODE_PARAMETERS["hybrid"]["success_rate_threshold"] = new_threshold
                                adjustment["adjustment_applied"] = True
                                adjustment["parameter"] = "success_rate_threshold"
                                adjustment["old_value"] = current_threshold
                                adjustment["new_value"] = new_threshold
                                adjustment["reason"] = f"精度スコア {accuracy_score:.2f} が低いため閾値を緩和"
                                adjustment["guardrail_applied"] = {
                                    "max_adjustment_limit": max_adjustment,
                                    "threshold_limit": {
                                        "min": min_threshold,
                                        "max": max_threshold
                                    },
                                    "frequency_check": frequency_check
                                }
                            else:
                                adjustment["adjustment_applied"] = False
                                adjustment["reason"] = f"調整頻度制限によりスキップ: {frequency_check.get('reason', 'Unknown')}"
                                adjustment["guardrail_applied"] = {
                                    "frequency_check": frequency_check
                                }
                        else:
                            adjustment["adjustment_applied"] = False
                            adjustment["reason"] = f"ガードレール制限により調整をスキップ（現在: {current_threshold:.2f}, 提案: {proposed_threshold:.2f}, 上限: {max_threshold:.2f}）"
                    
                    elif reason_key == "low_stability":
                        # stability_score の閾値（0.6）を緩める（+0.05-0.1）
                        # 注: 現在は_determine_effective_mode内でハードコードされているが、
                        # 将来的にはMODE_PARAMETERSに追加可能
                        adjustment["parameter"] = "stability_threshold"
                        adjustment["message"] = "stability_thresholdは現在ハードコードされています（将来対応）"
                
                # 精度スコア > 0.8 → 閾値を厳しくする可能性（判断が緩すぎる可能性）
                # ただし、成功率が高いなら現状維持が良いので、今回は調整しない
                # （将来: 精度が高すぎる場合は閾値を厳しくして、より早期に判断）
                
                adjustments.append(adjustment)
            
            # 調整があった場合はログと履歴保存
            applied_adjustments = [a for a in adjustments if a.get("adjustment_applied", False)]
            if applied_adjustments:
                for adj in applied_adjustments:
                    logger.info(
                        f"[ExplorationModeManager] Auto-tuned threshold: "
                        f"{adj['parameter']} {adj['old_value']:.3f} → {adj['new_value']:.3f} "
                        f"(reason: {adj['reason']})"
                    )
                
                # チューニング履歴を保存
                self._save_tuning_history(applied_adjustments, analysis)
            
            return {
                "status": "ok",
                "adjustments": adjustments,
                "applied_count": len(applied_adjustments),
                "adjusted_at": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(
                f"[ExplorationModeManager] Auto-tune failed: {e}",
                exc_info=True
            )
            return {
                "status": "error",
                "message": str(e),
                "adjustments": []
            }
    
    def get_tuning_status(self) -> Dict[str, Any]:
        """
        現在のチューニング状態を取得
        
        Returns
        -------
        Dict[str, Any]
            チューニング状態
        """
        hybrid_config = self.MODE_PARAMETERS.get("hybrid", {})
        
        # ガードレール設定も含める
        guardrail_limits = self.GUARDRAILS["threshold_limits"]["success_rate_threshold"]
        current_threshold = hybrid_config.get("success_rate_threshold", 0.8)
        
        return {
            "hybrid_thresholds": {
                "success_rate_threshold": current_threshold,
                "mode_switch_cooldown": hybrid_config.get("mode_switch_cooldown", 300),
            },
            "guardrails": {
                "success_rate_threshold": {
                    "current": current_threshold,
                    "min": guardrail_limits.get("min", 0.65),
                    "max": guardrail_limits.get("max", 0.90),
                    "max_adjustment_per_tune": guardrail_limits.get("max_adjustment_per_tune", 0.10),
                    "within_limits": (
                        guardrail_limits.get("min", 0.65) <= current_threshold <= guardrail_limits.get("max", 0.90)
                    )
                }
            },
            "current_mode": self.current_mode,
            "effective_mode": self.hybrid_effective_mode if self.current_mode == "hybrid" else None,
            "checked_at": datetime.now(timezone.utc).isoformat()
        }
    
    def _check_adjustment_frequency(self, reason_key: str) -> Dict[str, Any]:
        """
        調整頻度制限をチェック（Guardrail②）
        
        Parameters
        ----------
        reason_key : str
            判断理由キー
        
        Returns
        -------
        Dict[str, Any]
            チェック結果（allowed, reason, last_adjustment_timeなど）
        """
        if not self.tuning_history_file or not self.tuning_history_file.exists():
            return {
                "allowed": True,
                "reason": "No tuning history file (first adjustment)"
            }
        
        try:
            frequency_config = self.GUARDRAILS["adjustment_frequency"]
            max_per_day = frequency_config.get("max_adjustments_per_day", 1)
            cooldown_hours = frequency_config.get("cooldown_hours", 6)
            
            now = datetime.now(timezone.utc)
            today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            cooldown_delta = timedelta(hours=cooldown_hours)
            
            # チューニング履歴を読み込み
            adjustments_today = []
            last_adjustment_time = None
            
            with open(self.tuning_history_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        try:
                            record = json.loads(line)
                            record_reason = record.get("reason_key", "")
                            record_time_str = record.get("timestamp", "")
                            
                            if record_reason == reason_key and record_time_str:
                                try:
                                    record_time = datetime.fromisoformat(
                                        record_time_str.replace("Z", "+00:00")
                                    )
                                    
                                    # 今日の調整をカウント
                                    if record_time >= today_start:
                                        adjustments_today.append(record_time)
                                    
                                    # 最後の調整時刻を記録
                                    if last_adjustment_time is None or record_time > last_adjustment_time:
                                        last_adjustment_time = record_time
                                        
                                except Exception:
                                    continue
                        except json.JSONDecodeError:
                            continue
            
            # 1日あたりの最大調整回数チェック
            if len(adjustments_today) >= max_per_day:
                return {
                    "allowed": False,
                    "reason": f"1日あたりの最大調整回数に達しています（{max_per_day}回/日、今日: {len(adjustments_today)}回）",
                    "adjustments_today": len(adjustments_today),
                    "max_per_day": max_per_day,
                    "last_adjustment_time": last_adjustment_time.isoformat() if last_adjustment_time else None
                }
            
            # クールダウン期間チェック
            if last_adjustment_time:
                elapsed = now - last_adjustment_time
                if elapsed < cooldown_delta:
                    remaining_hours = (cooldown_delta - elapsed).total_seconds() / 3600
                    return {
                        "allowed": False,
                        "reason": f"クールダウン期間中です（残り: {remaining_hours:.1f}時間）",
                        "last_adjustment_time": last_adjustment_time.isoformat(),
                        "cooldown_hours": cooldown_hours,
                        "remaining_hours": remaining_hours
                    }
            
            return {
                "allowed": True,
                "reason": "Frequency check passed",
                "adjustments_today": len(adjustments_today),
                "max_per_day": max_per_day,
                "last_adjustment_time": last_adjustment_time.isoformat() if last_adjustment_time else None,
                "cooldown_hours": cooldown_hours
            }
            
        except Exception as e:
            logger.warning(
                f"[ExplorationModeManager] Frequency check failed: {e}, allowing adjustment"
            )
            # チェック失敗時は安全側に倒して許可（ログは残す）
            return {
                "allowed": True,
                "reason": f"Frequency check error (allowed for safety): {str(e)}"
            }
    
    def _save_tuning_history(
        self,
        adjustments: List[Dict[str, Any]],
        analysis: Dict[str, Any]
    ):
        """
        チューニング履歴を保存
        
        Parameters
        ----------
        adjustments : List[Dict[str, Any]]
            適用された調整
        analysis : Dict[str, Any]
            分析結果（精度スコアなど）
        """
        if not self.tuning_history_file:
            return
        
        try:
            timestamp = datetime.now(timezone.utc)
            
            for adj in adjustments:
                # 該当する理由の精度スコアを取得
                reason_key = adj.get("reason_key", "")
                reason_stats = analysis.get(reason_key, {})
                accuracy_score = reason_stats.get("accuracy_score", 0.0)
                
                tuning_record = {
                    "timestamp": timestamp.isoformat(),
                    "parameter": adj.get("parameter", ""),
                    "reason_key": reason_key,
                    "old_value": adj.get("old_value", 0.0),
                    "new_value": adj.get("new_value", 0.0),
                    "accuracy_score_before": accuracy_score,
                    "adjustment_reason": adj.get("reason", ""),
                    "count": adj.get("count", 0),
                    "rollback_applied": False,  # 後で更新される可能性がある
                    "rollback_reason": None
                }
                
                # JSONL形式で追記
                with open(self.tuning_history_file, "a", encoding="utf-8") as f:
                    f.write(json.dumps(tuning_record, ensure_ascii=False) + "\n")
            
            logger.debug(f"[ExplorationModeManager] Tuning history saved: {len(adjustments)} adjustments")
            
        except Exception as e:
            logger.error(
                f"[ExplorationModeManager] Failed to save tuning history: {e}",
                exc_info=True
            )
    
    def get_learning_curve(self, reason_key: Optional[str] = None) -> Dict[str, Any]:
        """
        学習曲線データを取得（精度スコアと閾値の時系列）
        
        Parameters
        ----------
        reason_key : Optional[str]
            特定の理由キーでフィルタ（Noneの場合は全て）
        
        Returns
        -------
        Dict[str, Any]
            学習曲線データ
        """
        if not self.history_file or not self.history_file.exists():
            return {
                "status": "no_data",
                "message": "History file not found",
                "curves": {}
            }
        
        try:
            # 履歴を読み込み
            records = []
            with open(self.history_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        try:
                            record = json.loads(line)
                            if record.get("metrics_after") is not None:
                                records.append(record)
                        except json.JSONDecodeError:
                            continue
            
            # 時系列でソート
            records.sort(key=lambda x: x.get("timestamp", ""))
            
            # 理由別に時系列データを構築
            curves: Dict[str, Dict[str, List[Any]]] = {}
            
            for record in records:
                switch_reason = record.get("switch_reason", {})
                details = switch_reason.get("details", {})
                
                for rk, _ in details.items():
                    if reason_key and rk != reason_key:
                        continue
                    
                    if rk not in curves:
                        curves[rk] = {
                            "timestamps": [],
                            "accuracy_scores": [],
                            "success_rates_after": [],
                            "success_improvements": []
                        }
                    
                    timestamp = record.get("timestamp", "")
                    metrics_after = record.get("metrics_after", {})
                    metrics_before = record.get("metrics_before", {})
                    
                    # この時点での精度を計算（簡易版）
                    after_success = metrics_after.get("success_rate", 0.0)
                    before_success = (
                        metrics_before.get("mean_success", 0.0) or
                        metrics_before.get("success_rate", 0.0)
                    )
                    improvement = after_success - before_success if (before_success is not None and after_success is not None) else 0.0
                    healthy = 1.0 if metrics_after.get("overall_status") == "healthy" else 0.0
                    accuracy = (improvement * 0.5 + healthy * 0.5)  # 簡易精度スコア
                    
                    curves[rk]["timestamps"].append(timestamp)
                    curves[rk]["accuracy_scores"].append(accuracy)
                    curves[rk]["success_rates_after"].append(after_success)
                    curves[rk]["success_improvements"].append(improvement)
            
            # チューニング履歴を読み込み（閾値の変遷）
            threshold_history: Dict[str, List[Dict[str, Any]]] = {}
            
            if self.tuning_history_file and self.tuning_history_file.exists():
                with open(self.tuning_history_file, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.strip():
                            try:
                                tuning_record = json.loads(line)
                                param = tuning_record.get("parameter", "")
                                if param not in threshold_history:
                                    threshold_history[param] = []
                                threshold_history[param].append(tuning_record)
                            except json.JSONDecodeError:
                                continue
            
            return {
                "status": "ok",
                "curves": curves,
                "threshold_history": threshold_history,
                "analyzed_at": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(
                f"[ExplorationModeManager] Failed to get learning curve: {e}",
                exc_info=True
            )
            return {
                "status": "error",
                "message": str(e),
                "curves": {}
            }
    
    def check_and_rollback(self) -> Dict[str, Any]:
        """
        調整後の悪化を検出してロールバック（Guardrail③）
        
        Returns
        -------
        Dict[str, Any]
            ロールバック結果
        """
        if not self.tuning_history_file or not self.tuning_history_file.exists():
            return {
                "status": "no_data",
                "message": "No tuning history to evaluate",
                "rollbacks": []
            }
        
        if not self.history_file or not self.history_file.exists():
            return {
                "status": "no_data",
                "message": "No switch history to evaluate",
                "rollbacks": []
            }
        
        try:
            rollback_config = self.GUARDRAILS["rollback"]
            evaluation_window = rollback_config.get("evaluation_window", 5)
            degradation_threshold = rollback_config.get("success_rate_degradation_threshold", -0.05)
            healthy_rate_threshold = rollback_config.get("healthy_rate_threshold", 0.6)
            
            # チューニング履歴を読み込み（未ロールバックのもののみ）
            tuning_records = []
            with open(self.tuning_history_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        try:
                            record = json.loads(line)
                            if not record.get("rollback_applied", False):
                                tuning_records.append(record)
                        except json.JSONDecodeError:
                            continue
            
            # 時系列でソート（古い順）
            tuning_records.sort(key=lambda x: x.get("timestamp", ""))
            
            rollbacks = []
            
            for tuning_record in tuning_records:
                tuning_time_str = tuning_record.get("timestamp", "")
                parameter = tuning_record.get("parameter", "")
                reason_key = tuning_record.get("reason_key", "")
                old_value = tuning_record.get("old_value", 0.0)
                new_value = tuning_record.get("new_value", 0.0)
                
                if not tuning_time_str or parameter != "success_rate_threshold":
                    continue
                
                try:
                    tuning_time = datetime.fromisoformat(tuning_time_str.replace("Z", "+00:00"))
                except Exception:
                    continue
                
                # 調整後の判断履歴を取得
                post_adjustment_records = []
                with open(self.history_file, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.strip():
                            try:
                                record = json.loads(line)
                                record_time_str = record.get("timestamp", "")
                                record_reason = record.get("switch_reason", {})
                                record_details = record_reason.get("details", {})
                                
                                if record_time_str and reason_key in record_details:
                                    try:
                                        record_time = datetime.fromisoformat(
                                            record_time_str.replace("Z", "+00:00")
                                        )
                                        if record_time > tuning_time and record.get("metrics_after"):
                                            post_adjustment_records.append(record)
                                    except Exception:
                                        continue
                            except json.JSONDecodeError:
                                continue
                
                # 評価ウィンドウ分のデータがあるか確認
                if len(post_adjustment_records) < evaluation_window:
                    continue  # まだ評価に十分なデータがない
                
                # 評価ウィンドウ分のデータを取得
                evaluation_records = post_adjustment_records[:evaluation_window]
                
                # 調整前のメトリクス（チューニング履歴から）
                before_accuracy = tuning_record.get("accuracy_score_before", 0.5)
                
                # 調整後のメトリクスを計算
                after_success_rates = [
                    r.get("metrics_after", {}).get("success_rate", 0.0)
                    for r in evaluation_records
                    if r.get("metrics_after", {}).get("success_rate") is not None
                ]
                after_healthy_count = sum(
                    1 for r in evaluation_records
                    if r.get("metrics_after", {}).get("overall_status") == "healthy"
                )
                
                if not after_success_rates:
                    continue
                
                avg_after_success = sum(after_success_rates) / len(after_success_rates)
                after_healthy_rate = after_healthy_count / len(evaluation_records)
                
                # 簡易精度スコア（調整後）
                after_accuracy = (avg_after_success * 0.5 + after_healthy_rate * 0.5)
                
                # ロールバック判定
                should_rollback = False
                rollback_reason = None
                
                # 成功率の悪化チェック
                if before_accuracy > 0 and (after_accuracy - before_accuracy) < degradation_threshold:
                    should_rollback = True
                    rollback_reason = (
                        f"成功率が悪化（調整前: {before_accuracy:.3f}, "
                        f"調整後: {after_accuracy:.3f}, 悪化: {after_accuracy - before_accuracy:.3f}）"
                    )
                
                # 健全率の低下チェック
                if after_healthy_rate < healthy_rate_threshold:
                    should_rollback = True
                    if rollback_reason:
                        rollback_reason += f" + 健全率が低下（{after_healthy_rate:.1%} < {healthy_rate_threshold:.1%}）"
                    else:
                        rollback_reason = f"健全率が低下（{after_healthy_rate:.1%} < {healthy_rate_threshold:.1%}）"
                
                if should_rollback:
                    # ロールバック実行
                    hybrid_config = self.MODE_PARAMETERS.get("hybrid", {})
                    hybrid_config["success_rate_threshold"] = old_value
                    
                    # チューニング履歴を更新
                    self._update_tuning_history_rollback(tuning_time_str, rollback_reason)
                    
                    rollbacks.append({
                        "parameter": parameter,
                        "reason_key": reason_key,
                        "rolled_back_from": new_value,
                        "rolled_back_to": old_value,
                        "reason": rollback_reason,
                        "before_accuracy": before_accuracy,
                        "after_accuracy": after_accuracy,
                        "evaluation_records_count": len(evaluation_records),
                        "rolled_back_at": datetime.now(timezone.utc).isoformat()
                    })
                    
                    logger.warning(
                        f"[ExplorationModeManager] Rollback applied: "
                        f"{parameter} {new_value:.3f} → {old_value:.3f} "
                        f"(Reason: {rollback_reason})"
                    )
            
            return {
                "status": "ok",
                "rollbacks": rollbacks,
                "rollback_count": len(rollbacks),
                "checked_at": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(
                f"[ExplorationModeManager] Rollback check failed: {e}",
                exc_info=True
            )
            return {
                "status": "error",
                "message": str(e),
                "rollbacks": []
            }
    
    def _update_tuning_history_rollback(self, tuning_timestamp: str, rollback_reason: str):
        """
        チューニング履歴にロールバック情報を記録
        
        Parameters
        ----------
        tuning_timestamp : str
            ロールバック対象の調整時刻
        rollback_reason : str
            ロールバック理由
        """
        if not self.tuning_history_file or not self.tuning_history_file.exists():
            return
        
        try:
            records = []
            updated = False
            
            with open(self.tuning_history_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        record = json.loads(line)
                        records.append(record)
                        
                        # 該当するレコードを更新
                        if record.get("timestamp") == tuning_timestamp:
                            record["rollback_applied"] = True
                            record["rollback_reason"] = rollback_reason
                            record["rollback_timestamp"] = datetime.now(timezone.utc).isoformat()
                            updated = True
            
            if updated:
                with open(self.tuning_history_file, "w", encoding="utf-8") as f:
                    for record in records:
                        f.write(json.dumps(record, ensure_ascii=False) + "\n")
                
                logger.debug(f"[ExplorationModeManager] Tuning history updated with rollback info")
            
        except Exception as e:
            logger.error(
                f"[ExplorationModeManager] Failed to update tuning history with rollback: {e}",
                exc_info=True
            )
    
    def get_persona_reason_matrix(self, limit: Optional[int] = None) -> Dict[str, Any]:
        """
        人格×判断理由マトリクスを計算
        
        Parameters
        ----------
        limit : Optional[int]
            集計対象の履歴件数上限（Noneの場合は全て）
        
        Returns
        -------
        Dict[str, Any]
            人格×判断理由マトリクス
        """
        if not self.history_file or not self.history_file.exists():
            return {
                "status": "no_data",
                "message": "History file not found",
                "matrix": {}
            }
        
        try:
            # JSONLファイルを読み込み
            records = []
            with open(self.history_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        try:
                            record = json.loads(line)
                            if record.get("metrics_after") is not None:
                                records.append(record)
                        except json.JSONDecodeError:
                            continue
            
            # 件数制限
            if limit:
                records = records[-limit:]
            
            if not records:
                return {
                    "status": "no_data",
                    "message": "No records with metrics_after found",
                    "matrix": {}
                }
            
            # 人格×判断理由の組み合わせで集計
            matrix: Dict[str, Dict[str, Dict[str, Any]]] = {}
            # 構造: matrix[persona][reason_key] = stats
            
            for record in records:
                effective_mode = record.get("effective_mode", "unknown")
                switch_reason = record.get("switch_reason", {})
                details = switch_reason.get("details", {})
                metrics_before = record.get("metrics_before", {})
                metrics_after = record.get("metrics_after", {})
                
                # 各判断理由について
                for reason_key in details.keys():
                    if effective_mode not in matrix:
                        matrix[effective_mode] = {}
                    
                    if reason_key not in matrix[effective_mode]:
                        matrix[effective_mode][reason_key] = {
                            "count": 0,
                            "success_rates_after": [],
                            "elo_deltas": [],
                            "success_improvements": [],
                            "healthy_count": 0,
                            "total_count": 0
                        }
                    
                    stats = matrix[effective_mode][reason_key]
                    stats["count"] += 1
                    
                    # 切替後成功率
                    after_success = metrics_after.get("success_rate", 0.0)
                    if after_success is not None:
                        stats["success_rates_after"].append(after_success)
                    
                    # ELO変動
                    elo_delta = metrics_after.get("elo_delta", 0.0)
                    if elo_delta is not None:
                        stats["elo_deltas"].append(elo_delta)
                    
                    # 成功率改善
                    before_success = (
                        metrics_before.get("mean_success", 0.0) or
                        metrics_before.get("success_rate", 0.0)
                    )
                    if before_success is not None and after_success is not None:
                        improvement = after_success - before_success
                        stats["success_improvements"].append(improvement)
                    
                    # 健全性
                    overall_status = metrics_after.get("overall_status", "unknown")
                    stats["total_count"] += 1
                    if overall_status == "healthy":
                        stats["healthy_count"] += 1
            
            # 集計結果を計算
            matrix_results = {}
            
            for persona, reasons in matrix.items():
                matrix_results[persona] = {}
                
                for reason_key, stats in reasons.items():
                    if stats["count"] == 0:
                        continue
                    
                    # 平均値を計算
                    avg_success = (
                        sum(stats["success_rates_after"]) / len(stats["success_rates_after"])
                        if stats["success_rates_after"] else 0.0
                    )
                    
                    avg_elo = (
                        sum(stats["elo_deltas"]) / len(stats["elo_deltas"])
                        if stats["elo_deltas"] else 0.0
                    )
                    
                    avg_improvement = (
                        sum(stats["success_improvements"]) / len(stats["success_improvements"])
                        if stats["success_improvements"] else 0.0
                    )
                    
                    healthy_rate = (
                        stats["healthy_count"] / stats["total_count"]
                        if stats["total_count"] > 0 else 0.0
                    )
                    
                    # 精度スコア
                    accuracy = (avg_improvement * 0.5 + healthy_rate * 0.5)
                    
                    # 評価（簡易版）
                    if accuracy >= 0.75 and avg_success >= 0.85:
                        evaluation = "◎ Excellent"
                    elif accuracy >= 0.6 and avg_success >= 0.75:
                        evaluation = "○ Good"
                    elif accuracy >= 0.4:
                        evaluation = "△ Fair"
                    else:
                        evaluation = "× Poor"
                    
                    matrix_results[persona][reason_key] = {
                        "count": stats["count"],
                        "avg_success_rate": round(avg_success, 3),
                        "avg_elo_delta": round(avg_elo, 2),
                        "avg_improvement": round(avg_improvement, 3),
                        "healthy_rate": round(healthy_rate, 3),
                        "accuracy_score": round(accuracy, 3),
                        "evaluation": evaluation
                    }
            
            return {
                "status": "ok",
                "total_records_analyzed": len(records),
                "matrix": matrix_results,
                "analyzed_at": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(
                f"[ExplorationModeManager] Failed to calculate persona-reason matrix: {e}",
                exc_info=True
            )
            return {
                "status": "error",
                "message": str(e),
                "matrix": {}
            }

