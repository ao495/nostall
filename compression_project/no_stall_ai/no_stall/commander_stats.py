"""
commander_stats.py
Commander Statistics - 成功率・ELO・パターンマッチの記録と管理
"""
import json
import logging
from pathlib import Path
from typing import Dict, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime, timezone

logger = logging.getLogger("commander_stats")

# 統計ファイルのパス
STATS_FILE = Path(__file__).parent / "config" / "commander_stats.json"


@dataclass
class CommanderStats:
    """Commander統計情報"""
    name: str
    success_count: int = 0
    failure_count: int = 0
    elo_rating: float = 1000.0  # デフォルトELO
    total_residual_sum: float = 0.0
    total_residual_count: int = 0
    win_streak: int = 0  # 連勝数
    loss_streak: int = 0  # 連敗数
    
    @property
    def success_rate(self) -> float:
        """成功率を計算"""
        total = self.success_count + self.failure_count
        if total == 0:
            return 0.5  # デフォルト値
        return self.success_count / total
    
    @property
    def avg_residual(self) -> float:
        """平均残差を計算"""
        if self.total_residual_count == 0:
            return 1.0  # デフォルト値
        return self.total_residual_sum / self.total_residual_count


class CommanderStatsManager:
    """Commander統計の管理"""
    
    def __init__(self, stats_file: Path = STATS_FILE):
        self.stats_file = stats_file
        self.stats: Dict[str, CommanderStats] = {}
        self._load_stats()
    
    def _load_stats(self) -> None:
        """統計を読み込む"""
        if not self.stats_file.exists():
            logger.info(f"[CommanderStats] Stats file not found: {self.stats_file}, using defaults")
            return
        
        try:
            data = json.loads(self.stats_file.read_text(encoding="utf-8"))
            dirty = False  # 旧フォーマットからのマイグレーションが必要か
            for name, stat_data in data.items():
                # 古いデータとの互換性のため、デフォルト値を設定
                if "win_streak" not in stat_data:
                    stat_data["win_streak"] = 0
                    dirty = True
                if "loss_streak" not in stat_data:
                    stat_data["loss_streak"] = 0
                    dirty = True
                self.stats[name] = CommanderStats(**stat_data)
            logger.info(f"[CommanderStats] Loaded stats for {len(self.stats)} commanders")
            # マイグレーション後に保存し直す
            if dirty:
                self._save_stats()
        except Exception as e:
            logger.error(f"[CommanderStats] Failed to load stats: {e}")
    
    def _save_stats(self) -> None:
        """統計を保存"""
        try:
            self.stats_file.parent.mkdir(parents=True, exist_ok=True)
            data = {
                name: asdict(stats)
                for name, stats in self.stats.items()
            }
            self.stats_file.write_text(
                json.dumps(data, indent=2, ensure_ascii=False),
                encoding="utf-8"
            )
        except Exception as e:
            logger.error(f"[CommanderStats] Failed to save stats: {e}")
    
    def get_stats(self, commander_name: str) -> CommanderStats:
        """Commander統計を取得（存在しない場合は作成）"""
        if commander_name not in self.stats:
            self.stats[commander_name] = CommanderStats(name=commander_name)
        return self.stats[commander_name]
    
    def record_success(
        self,
        commander_name: str,
        residual_score: Optional[float] = None
    ) -> None:
        """成功を記録"""
        stats = self.get_stats(commander_name)
        stats.success_count += 1
        if residual_score is not None:
            stats.total_residual_sum += residual_score
            stats.total_residual_count += 1
        self._save_stats()
        logger.debug(f"[CommanderStats] Recorded success for {commander_name} (rate={stats.success_rate:.3f})")
    
    def record_failure(
        self,
        commander_name: str,
        residual_score: Optional[float] = None
    ) -> None:
        """失敗を記録"""
        stats = self.get_stats(commander_name)
        stats.failure_count += 1
        if residual_score is not None:
            stats.total_residual_sum += residual_score
            stats.total_residual_count += 1
        self._save_stats()
        logger.debug(f"[CommanderStats] Recorded failure for {commander_name} (rate={stats.success_rate:.3f})")
    
    def update_elo(
        self,
        commander_name: str,
        success: bool,
        opponent_elo: Optional[float] = None,
        k_factor: Optional[float] = None,
        rating_diff: Optional[float] = None,
        residual_gap: Optional[float] = None,
        final_weight_diff: Optional[float] = None,
        expected_winner: Optional[str] = None,
        actual_winner: Optional[str] = None
    ) -> float:
        """
        ELOレーティングを更新（チューニング版）
        
        Parameters
        ----------
        commander_name : str
            Commander名
        success : bool
            成功したかどうか
        opponent_elo : Optional[float]
            対戦相手のELO（Noneの場合は平均ELOを使用）
        k_factor : Optional[float]
            Kファクター（Noneの場合は動的調整）
        rating_diff : Optional[float]
            ELO差（動的K値計算用）
        residual_gap : Optional[float]
            残差の差（動的K値計算用）
        final_weight_diff : Optional[float]
            final_weightの差（大差勝利ボーナス用）
        expected_winner : Optional[str]
            期待された勝者（逆転勝利ボーナス用）
        actual_winner : Optional[str]
            実際の勝者（逆転勝利ボーナス用）
        
        Returns
        -------
        float
            更新後のELO
        """
        stats = self.get_stats(commander_name)
        current_elo = stats.elo_rating
        
        # 対戦相手のELOを決定
        if opponent_elo is None:
            # 全Commanderの平均ELOを使用
            if len(self.stats) > 1:
                opponent_elo = sum(s.elo_rating for s in self.stats.values()) / len(self.stats)
            else:
                opponent_elo = 1000.0
        
        # 期待スコアを計算（ELO式）
        # OverflowError対策：指数部分をクリップ（-300から300の範囲に制限）
        # 10.0 ** 300 でもオーバーフローする可能性があるため、より安全な範囲に制限
        exponent = (opponent_elo - current_elo) / 400.0
        # 指数が大きすぎると10.0 ** exponentがオーバーフローするため、クリップ
        # -300から300の範囲に制限（10.0 ** 300 ≈ 1e300 は安全）
        exponent = max(-300.0, min(300.0, exponent))
        # さらに安全のため、math.expを使った計算に変更
        import math
        try:
            expected_score = 1.0 / (1.0 + 10.0 ** exponent)
        except OverflowError:
            # オーバーフローした場合は極端な値を返す
            if exponent > 0:
                expected_score = 0.0  # 相手が圧倒的に強い
            else:
                expected_score = 1.0  # 自分が圧倒的に強い
        
        # 実際のスコア
        actual_score = 1.0 if success else 0.0
        
        # ① K値の動的調整
        if k_factor is None:
            # 連勝数を取得
            streak = stats.win_streak if success else stats.loss_streak
            
            # 動的K値計算
            if streak >= 3:
                k_factor = 48.0  # ノってる時は価値が高い
            elif rating_diff is not None and abs(rating_diff) >= 50:
                k_factor = 24.0  # 格上 vs 格下 の場合は慎重に
            elif residual_gap is not None and residual_gap <= 0.02:
                k_factor = 16.0  # ほぼ互角の場合はブレを抑える
            else:
                k_factor = 32.0  # デフォルト
        else:
            k_factor = k_factor
        
        # ELOレーティングの基本更新
        rating_change = k_factor * (actual_score - expected_score)
        
        # ② 連勝ボーナス
        if success:
            stats.win_streak += 1
            stats.loss_streak = 0
            if stats.win_streak >= 2:
                streak_bonus = stats.win_streak * 2.0  # 連勝数×2ポイント追加
                rating_change += streak_bonus
                logger.debug(f"[CommanderStats] Win streak bonus: +{streak_bonus:.1f} (streak={stats.win_streak})")
        else:
            stats.win_streak = 0
            stats.loss_streak += 1
        
        # ③ 大差勝利ボーナス
        if success and final_weight_diff is not None:
            if abs(final_weight_diff) > 0.3:
                winner_bonus = 8.0
                rating_change += winner_bonus
                logger.debug(f"[CommanderStats] Big win bonus: +{winner_bonus:.1f} (weight_diff={final_weight_diff:.3f})")
            elif abs(final_weight_diff) > 0.15:
                winner_bonus = 4.0
                rating_change += winner_bonus
                logger.debug(f"[CommanderStats] Medium win bonus: +{winner_bonus:.1f} (weight_diff={final_weight_diff:.3f})")
        
        # ④ 逆転勝利ボーナス
        if success and expected_winner is not None and actual_winner is not None:
            if expected_winner != actual_winner and actual_winner == commander_name:
                comeback_bonus = 12.0
                rating_change += comeback_bonus
                logger.info(f"[CommanderStats] Comeback victory bonus: +{comeback_bonus:.1f} (expected={expected_winner}, actual={actual_winner})")
        
        new_elo = current_elo + rating_change
        stats.elo_rating = new_elo
        
        self._save_stats()
        logger.info(
            f"[CommanderStats] Updated ELO for {commander_name}: "
            f"{current_elo:.1f} → {new_elo:.1f} (change: {rating_change:+.1f}, "
            f"k_factor={k_factor:.1f}, streak={stats.win_streak if success else stats.loss_streak})"
        )
        
        return new_elo
    
    def get_success_rate(self, commander_name: str) -> float:
        """成功率を取得"""
        stats = self.get_stats(commander_name)
        return stats.success_rate
    
    def get_elo(self, commander_name: str) -> float:
        """ELOレーティングを取得"""
        stats = self.get_stats(commander_name)
        return stats.elo_rating
    
    def get_avg_residual(self, commander_name: str) -> float:
        """平均残差を取得"""
        stats = self.get_stats(commander_name)
        return stats.avg_residual


# グローバルインスタンス
_stats_manager = None


def get_stats_manager() -> CommanderStatsManager:
    """統計マネージャーのシングルトン取得"""
    global _stats_manager
    if _stats_manager is None:
        _stats_manager = CommanderStatsManager()
    return _stats_manager

