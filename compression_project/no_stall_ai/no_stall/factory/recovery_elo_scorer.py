"""
recovery_elo_scorer.py
RecoveryELOScorer - 復旧ELOスコアリングシステム (C-2)

各Miniの修復成功率・回復速度・安定度をELO式で評価
"""
from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone

logger = logging.getLogger("recovery_elo_scorer")


class RecoveryELOScorer:
    """
    復旧ELOスコアリングシステム（C-2）
    
    各Miniの修復成功率・回復速度・安定度をELO式で評価し、
    Commanderが「どのMiniが最も有能か」を学習的に判断する
    """
    
    # ELOシステムの定数
    INITIAL_ELO = 1500  # 初期ELOスコア
    K_FACTOR = 32  # スコア変動の係数（大きいほど変動が大きい）
    EXPECTED_SCORE_SCALE = 400  # 期待スコア計算のスケール
    
    def __init__(
        self,
        pattern_registry: Optional[Any] = None,
        base_elo: int = INITIAL_ELO
    ):
        """
        Parameters
        ----------
        pattern_registry : Optional[Any]
            Pattern Registryインスタンス
        base_elo : int
            ベースELOスコア（デフォルト: 1500）
        """
        self.pattern_registry = pattern_registry
        self.base_elo = base_elo
        
        # Mini別のELOスコアキャッシュ
        self.elo_scores: Dict[str, float] = {}
        
        # 統計情報のキャッシュ
        self.mini_stats: Dict[str, Dict[str, Any]] = {}
        
        # Adaptive ELO Freeze 機能
        self.frozen_elos: Dict[str, float] = {}  # 固定されたELOスコア
        self.freeze_status: Dict[str, bool] = {}  # Mini別のfreeze状態
        self.elo_history: Dict[str, List[float]] = {}  # ELO履歴（安定度判定用）
        self.freeze_threshold: float = 0.01  # 安定度閾値（1%以内の変動で安定と判定）
        self.history_window: int = 10  # 履歴ウィンドウサイズ（直近10回）
    
    def calculate_mini_elo(self, mini_name: str) -> Dict[str, Any]:
        """
        MiniのELOスコアを計算（C-2-1: 修復成功率の評価）
        
        Parameters
        ----------
        mini_name : str
            Miniの名前
        
        Returns
        -------
        Dict[str, Any]
            ELOスコアと統計情報
        """
        try:
            # Pattern RegistryからMiniのパターンを取得
            stats = self._get_mini_stats_from_registry(mini_name)
            
            if not stats:
                # パターンがない場合、初期スコアを返す
                return {
                    "mini_name": mini_name,
                    "elo_score": self.base_elo,
                    "success_rate": 0.0,
                    "avg_recovery_time_ms": 0.0,
                    "total_recoveries": 0,
                    "stability_score": 0.0,
                    "status": "no_data"
                }
            
            # 修復成功率を計算
            success_rate = self._calculate_success_rate(stats)
            
            # 平均回復時間を計算
            avg_recovery_time = self._calculate_avg_recovery_time(stats)
            
            # 安定度スコアを計算
            stability_score = self._calculate_stability_score(stats)
            
            # ELOスコアを計算
            elo_score = self._calculate_elo_from_stats(
                success_rate,
                avg_recovery_time,
                stability_score,
                stats.get("total_executions", 0)
            )
            
            result = {
                "mini_name": mini_name,
                "elo_score": elo_score,
                "success_rate": success_rate,
                "avg_recovery_time_ms": avg_recovery_time,
                "total_recoveries": stats.get("recovery_count", 0),
                "total_executions": stats.get("execution_count", 0),
                "stability_score": stability_score,
                "status": "calculated",
                "last_updated": datetime.now(timezone.utc).isoformat()
            }
            
            # キャッシュに保存
            self.elo_scores[mini_name] = elo_score
            self.mini_stats[mini_name] = result
            
            logger.info(f"[ELO] {mini_name}: ELO={elo_score:.1f}, "
                       f"Success={success_rate:.2f}, Time={avg_recovery_time:.1f}ms")
            
            return result
            
        except Exception as e:
            logger.error(f"[ELO] Failed to calculate ELO for {mini_name}: {e}", exc_info=True)
            return {
                "mini_name": mini_name,
                "elo_score": self.base_elo,
                "status": "error",
                "error": str(e)
            }
    
    def update_elo_after_recovery(
        self,
        mini_name: str,
        recovery_success: bool,
        recovery_time_ms: float,
        opponent_elo: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        復旧実行後にELOスコアを更新（C-2-2: 回復速度の評価）
        
        Parameters
        ----------
        mini_name : str
            Miniの名前
        recovery_success : bool
            復旧が成功したかどうか
        recovery_time_ms : float
            復旧にかかった時間（ミリ秒）
        opponent_elo : Optional[float]
            対戦相手（問題の難易度）のELO（オプション）
        
        Returns
        -------
        Dict[str, Any]
            更新後のELOスコアと変動情報
        """
        try:
            # 現在のELOスコアを取得
            current_elo = self.elo_scores.get(mini_name, self.base_elo)
            
            # 対戦相手（問題）のELOを決定
            # 復旧時間が短いほど問題の難易度が高いと仮定
            if opponent_elo is None:
                # 復旧時間から難易度を推定
                # 高速（<100ms）= 高難易度（1800）、低速（>1000ms）= 低難易度（1200）
                time_factor = max(0, min(1, (1000 - recovery_time_ms) / 1000))
                opponent_elo = 1200 + (time_factor * 600)
            
            # 期待スコアを計算
            expected_score = self._calculate_expected_score(current_elo, opponent_elo)
            
            # 実際のスコア（成功=1.0、失敗=0.0）
            actual_score = 1.0 if recovery_success else 0.0
            
            # 速度ボーナス（高速回復には追加ボーナス）
            speed_bonus = 0.0
            if recovery_success:
                if recovery_time_ms < 100:
                    speed_bonus = 0.1  # 10%ボーナス
                elif recovery_time_ms < 500:
                    speed_bonus = 0.05  # 5%ボーナス
            
            actual_score = min(1.0, actual_score + speed_bonus)
            
            # ELOスコアの更新
            elo_change = self.K_FACTOR * (actual_score - expected_score)
            new_elo = current_elo + elo_change
            
            # Freeze状態をチェック
            if self.freeze_status.get(mini_name, False):
                # Freezeされている場合は更新しない
                logger.info(f"[ELO] {mini_name} is frozen, skipping update")
                return {
                    "mini_name": mini_name,
                    "old_elo": current_elo,
                    "new_elo": current_elo,
                    "elo_change": 0.0,
                    "frozen": True,
                    "message": "ELO is frozen, update skipped"
                }
            
            # ELO履歴を更新
            if mini_name not in self.elo_history:
                self.elo_history[mini_name] = []
            self.elo_history[mini_name].append(new_elo)
            # 履歴ウィンドウサイズを制限
            if len(self.elo_history[mini_name]) > self.history_window:
                self.elo_history[mini_name] = self.elo_history[mini_name][-self.history_window:]
            
            # スコアを更新
            self.elo_scores[mini_name] = new_elo
            
            # 安定度をチェックして自動freeze判定
            if self._should_auto_freeze(mini_name):
                self.freeze_elo(mini_name, new_elo)
                logger.info(f"[ELO] {mini_name} auto-frozen at ELO={new_elo:.1f} (stability detected)")
            
            result = {
                "mini_name": mini_name,
                "old_elo": current_elo,
                "new_elo": new_elo,
                "elo_change": elo_change,
                "expected_score": expected_score,
                "actual_score": actual_score,
                "recovery_success": recovery_success,
                "recovery_time_ms": recovery_time_ms,
                "speed_bonus": speed_bonus,
                "last_updated": datetime.now(timezone.utc).isoformat()
            }
            
            logger.info(f"[ELO] {mini_name}: {current_elo:.1f} -> {new_elo:.1f} "
                       f"(Δ{elo_change:+.1f}, Success={recovery_success})")
            
            return result
            
        except Exception as e:
            logger.error(f"[ELO] Failed to update ELO for {mini_name}: {e}", exc_info=True)
            return {
                "mini_name": mini_name,
                "status": "error",
                "error": str(e)
            }
    
    def get_elo_rankings(self) -> List[Dict[str, Any]]:
        """
        Mini別のELOランキングを取得（C-2-3: Mini別のスコア管理）
        
        Returns
        -------
        List[Dict[str, Any]]
            ELOスコア順にソートされたMiniのリスト
        """
        try:
            rankings = []
            
            for mini_name, stats in self.mini_stats.items():
                rankings.append({
                    "mini_name": mini_name,
                    "elo_score": stats.get("elo_score", self.base_elo),
                    "success_rate": stats.get("success_rate", 0.0),
                    "avg_recovery_time_ms": stats.get("avg_recovery_time_ms", 0.0),
                    "stability_score": stats.get("stability_score", 0.0),
                    "total_recoveries": stats.get("total_recoveries", 0),
                    "status": stats.get("status", "unknown")
                })
            
            # ELOスコア順にソート（降順）
            rankings.sort(key=lambda x: x["elo_score"], reverse=True)
            
            return rankings
            
        except Exception as e:
            logger.error(f"[ELO] Failed to get rankings: {e}", exc_info=True)
            return []
    
    # 内部メソッド
    
    def _get_mini_stats_from_registry(self, mini_name: str) -> Optional[Dict[str, Any]]:
        """Pattern RegistryからMiniの統計情報を取得"""
        if not self.pattern_registry:
            return None
        
        try:
            # Pattern Registryのデータを取得
            # 実装は Pattern Registry の構造に依存
            registry_data = getattr(self.pattern_registry, 'registry', {})
            if not registry_data:
                return None
            
            # Miniに関連するパターンを収集
            mini_patterns = []
            for pattern_hash, pattern_data in registry_data.items():
                if isinstance(pattern_data, dict):
                    metadata = pattern_data.get("metadata", {})
                    if metadata.get("mini_name") == mini_name or \
                       metadata.get("operation") == mini_name:
                        mini_patterns.append(pattern_data)
            
            if not mini_patterns:
                return None
            
            # 統計を集計
            total_executions = sum(p.get("execution_count", 0) for p in mini_patterns)
            total_recoveries = sum(
                metadata.get("recovery_count", 0)
                for p in mini_patterns
                for metadata in [p.get("metadata", {})]
            )
            
            # 実行時間の平均
            execution_times = [
                p.get("avg_duration_ms", 0)
                for p in mini_patterns
                if p.get("avg_duration_ms", 0) > 0
            ]
            avg_execution_time = sum(execution_times) / len(execution_times) if execution_times else 0.0
            
            # 成功率の平均
            success_rates = [
                p.get("success_rate", 0.0)
                for p in mini_patterns
                if p.get("success_rate", 0.0) > 0
            ]
            avg_success_rate = sum(success_rates) / len(success_rates) if success_rates else 0.0
            
            return {
                "total_executions": total_executions,
                "recovery_count": total_recoveries,
                "avg_duration_ms": avg_execution_time,
                "success_rate": avg_success_rate,
                "patterns": mini_patterns
            }
            
        except Exception as e:
            logger.warning(f"[ELO] Failed to get stats from registry for {mini_name}: {e}")
            return None
    
    def _calculate_success_rate(self, stats: Dict[str, Any]) -> float:
        """修復成功率を計算"""
        total = stats.get("total_executions", 0)
        if total == 0:
            return 0.0
        
        # Pattern Registryから直接成功率を取得、または計算
        success_rate = stats.get("success_rate", 0.0)
        if success_rate > 0:
            return success_rate
        
        # フォールバック: 成功パターンの数から計算
        patterns = stats.get("patterns", [])
        successful_patterns = sum(1 for p in patterns if p.get("success_rate", 0.0) > 0.8)
        return successful_patterns / len(patterns) if patterns else 0.0
    
    def _calculate_avg_recovery_time(self, stats: Dict[str, Any]) -> float:
        """平均回復時間を計算"""
        return stats.get("avg_duration_ms", 0.0)
    
    def _calculate_stability_score(self, stats: Dict[str, Any]) -> float:
        """安定度スコアを計算（成功率の一貫性）"""
        patterns = stats.get("patterns", [])
        if not patterns:
            return 0.0
        
        # 各パターンの成功率の標準偏差を計算（低いほど安定）
        success_rates = [p.get("success_rate", 0.0) for p in patterns]
        if not success_rates:
            return 0.0
        
        avg_rate = sum(success_rates) / len(success_rates)
        variance = sum((r - avg_rate) ** 2 for r in success_rates) / len(success_rates)
        std_dev = math.sqrt(variance)
        
        # 標準偏差が小さいほど安定（スコアは高い）
        stability = max(0.0, 1.0 - (std_dev * 2))  # 標準偏差0.5以下で安定
        
        return stability
    
    def _calculate_elo_from_stats(
        self,
        success_rate: float,
        avg_recovery_time: float,
        stability_score: float,
        total_executions: int
    ) -> float:
        """
        統計情報からELOスコアを計算
        
        Parameters
        ----------
        success_rate : float
            修復成功率 (0.0-1.0)
        avg_recovery_time : float
            平均回復時間（ミリ秒）
        stability_score : float
            安定度スコア (0.0-1.0)
        total_executions : int
            総実行回数
        
        Returns
        -------
        float
            ELOスコア
        """
        # 基本スコア: 成功率に基づく（0.5 = 1500, 1.0 = 2000, 0.0 = 1000）
        base_elo = self.base_elo + ((success_rate - 0.5) * 1000)
        
        # 速度ボーナス: 高速回復にはボーナス（100ms以下で+100）
        speed_bonus = max(0, (1000 - avg_recovery_time) / 10)
        
        # 安定度ボーナス: 安定しているほどボーナス（最大+100）
        stability_bonus = stability_score * 100
        
        # 信頼度ボーナス: 実行回数が多いほど信頼度が高い（最大+50）
        confidence_bonus = min(50, total_executions / 10)
        
        elo_score = base_elo + speed_bonus + stability_bonus + confidence_bonus
        
        return round(elo_score, 1)
    
    def _calculate_expected_score(self, elo_a: float, elo_b: float) -> float:
        """
        ELOシステムの期待スコアを計算
        
        Parameters
        ----------
        elo_a : float
            プレイヤーAのELO
        elo_b : float
            プレイヤーB（対戦相手）のELO
        
        Returns
        -------
        float
            プレイヤーAの期待スコア（0.0-1.0）
        """
        expected = 1 / (1 + math.pow(10, (elo_b - elo_a) / self.EXPECTED_SCORE_SCALE))
        return expected
    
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
            if elo_value is None:
                elo_value = self.elo_scores.get(mini_name, self.base_elo)
            
            self.frozen_elos[mini_name] = elo_value
            self.freeze_status[mini_name] = True
            
            # 固定されたELOをスコアに反映
            self.elo_scores[mini_name] = elo_value
            
            result = {
                "mini_name": mini_name,
                "frozen_elo": elo_value,
                "status": "frozen",
                "frozen_at": datetime.now(timezone.utc).isoformat()
            }
            
            logger.info(f"[ELO] {mini_name} ELO frozen at {elo_value:.1f}")
            return result
            
        except Exception as e:
            logger.error(f"[ELO] Failed to freeze ELO for {mini_name}: {e}", exc_info=True)
            return {
                "mini_name": mini_name,
                "status": "error",
                "error": str(e)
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
            if mini_name not in self.freeze_status:
                return {
                    "mini_name": mini_name,
                    "status": "not_frozen",
                    "message": f"{mini_name} is not frozen"
                }
            
            self.freeze_status[mini_name] = False
            if mini_name in self.frozen_elos:
                del self.frozen_elos[mini_name]
            
            result = {
                "mini_name": mini_name,
                "status": "unfrozen",
                "unfrozen_at": datetime.now(timezone.utc).isoformat()
            }
            
            logger.info(f"[ELO] {mini_name} ELO unfrozen")
            return result
            
        except Exception as e:
            logger.error(f"[ELO] Failed to unfreeze ELO for {mini_name}: {e}", exc_info=True)
            return {
                "mini_name": mini_name,
                "status": "error",
                "error": str(e)
            }
    
    def get_freeze_status(self) -> Dict[str, Any]:
        """
        Freeze状態を取得
        
        Returns
        -------
        Dict[str, Any]
            Freeze状態情報
        """
        frozen_minis = [name for name, status in self.freeze_status.items() if status]
        
        return {
            "total_frozen": len(frozen_minis),
            "frozen_minis": frozen_minis,
            "frozen_elos": {name: self.frozen_elos.get(name, 0.0) for name in frozen_minis},
            "freeze_threshold": self.freeze_threshold,
            "history_window": self.history_window
        }
    
    def _should_auto_freeze(self, mini_name: str) -> bool:
        """
        MiniのELOが自動freezeすべき状態か判定
        
        Parameters
        ----------
        mini_name : str
            Miniの名前
        
        Returns
        -------
        bool
            自動freezeすべき場合True
        """
        # 既にfreezeされている場合はFalse
        if self.freeze_status.get(mini_name, False):
            return False
        
        # 履歴が不足している場合はFalse
        history = self.elo_history.get(mini_name, [])
        if len(history) < self.history_window:
            return False
        
        # 直近の履歴から変動率を計算
        recent_history = history[-self.history_window:]
        if len(recent_history) < 2:
            return False
        
        # 平均と標準偏差を計算
        avg_elo = sum(recent_history) / len(recent_history)
        variance = sum((elo - avg_elo) ** 2 for elo in recent_history) / len(recent_history)
        std_dev = math.sqrt(variance)
        
        # 変動率が閾値以下なら安定と判定
        if avg_elo > 0:
            coefficient_of_variation = std_dev / avg_elo
            if coefficient_of_variation <= self.freeze_threshold:
                return True
        
        return False

