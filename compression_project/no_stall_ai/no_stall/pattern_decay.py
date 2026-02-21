"""
pattern_decay.py
Pattern Decay - パターン衰退検知と管理

古いパターンを検知して衰退スコアを計算
"""
from __future__ import annotations

from typing import Dict, Any, List, Optional
from datetime import datetime, timezone, timedelta
from collections import defaultdict
import logging

logger = logging.getLogger("pattern_decay")


class PatternDecay:
    """
    パターン衰退検知クラス
    
    使用頻度が下がったパターン、成功率が低下傾向のパターン、
    似た強力パターンに吸収済みのパターンを検知
    """
    
    def __init__(self, decay_threshold: float = 0.7):
        """
        Parameters
        ----------
        decay_threshold : float
            衰退閾値（0.0-1.0、高いほど厳しい）
        """
        self.decay_threshold = decay_threshold
    
    def compute_decay(
        self,
        pattern_stats: Dict[str, Any],
        now: Optional[datetime] = None,
    ) -> float:
        """
        パターンの衰退スコアを計算（シンプル版）
        
        Parameters
        ----------
        pattern_stats : Dict[str, Any]
            パターン統計情報
            {
                "last_used": "2025-12-07T12:34:56",
                "success_rate": 0.92,
                "success_rate_trend": -0.05,  # 過去N回との比較
                "usage_recent": 3,            # 直近ウィンドウ
                "usage_past": 10,             # それ以前
            }
        now : Optional[datetime]
            現在時刻（テスト用）
        
        Returns
        -------
        float
            衰退スコア（0.0 = 健全、1.0 = 完全衰退）
        """
        now = now or datetime.now(timezone.utc)
        
        last_used_str = pattern_stats.get("last_used")
        if isinstance(last_used_str, str):
            try:
                last_used = datetime.fromisoformat(last_used_str.replace("Z", "+00:00"))
            except:
                last_used = datetime.now(timezone.utc)
        else:
            last_used = datetime.now(timezone.utc)
        
        days_inactive = (now - last_used).total_seconds() / 86400
        
        # 正規化
        inactivity = min(days_inactive / 30, 1.0)  # 30日で最大 1.0
        success_drop = max(-pattern_stats.get("success_rate_trend", 0.0), 0.0)
        usage_past = pattern_stats.get("usage_past", 1)
        usage_recent = pattern_stats.get("usage_recent", 0)
        usage_drop = max(usage_past - usage_recent, 0) / max(usage_past, 1)
        
        w1, w2, w3 = 0.4, 0.3, 0.3
        decay = w1 * inactivity + w2 * success_drop + w3 * usage_drop
        return min(decay, 1.0)
    
    def calculate_decay_score(
        self,
        pattern: Dict[str, Any],
        recent_usage_count: int,
        recent_success_rate: float,
        days_since_last_use: int,
        similar_strong_patterns: List[Dict[str, Any]],
    ) -> float:
        """
        パターンの衰退スコアを計算
        
        Parameters
        ----------
        pattern : Dict[str, Any]
            パターン情報
        recent_usage_count : int
            最近の使用回数（直近30日）
        recent_success_rate : float
            最近の成功率
        days_since_last_use : int
            最後の使用から経過した日数
        similar_strong_patterns : List[Dict[str, Any]]
            類似する強力なパターンのリスト
        
        Returns
        -------
        float
            衰退スコア（0.0 = 健全、1.0 = 完全衰退）
        """
        decay_factors = []
        
        # 因子1: 使用頻度の低下
        total_execution_count = pattern.get("execution_count", 0)
        if total_execution_count > 0:
            usage_ratio = recent_usage_count / total_execution_count
            if usage_ratio < 0.1:  # 最近の使用が全体の10%未満
                decay_factors.append(0.3)
            elif usage_ratio < 0.3:
                decay_factors.append(0.15)
        
        # 因子2: 成功率の低下
        original_success_rate = pattern.get("success_rate", 0.0)
        if original_success_rate > 0:
            success_rate_drop = original_success_rate - recent_success_rate
            if success_rate_drop > 0.2:  # 成功率が20%以上低下
                decay_factors.append(0.3)
            elif success_rate_drop > 0.1:
                decay_factors.append(0.15)
        
        # 因子3: 最後の使用からの経過日数
        if days_since_last_use > 90:  # 90日以上未使用
            decay_factors.append(0.2)
        elif days_since_last_use > 30:
            decay_factors.append(0.1)
        
        # 因子4: 類似する強力なパターンの存在
        if similar_strong_patterns:
            # 類似パターンの平均成功率が現在のパターンより高い場合
            avg_similar_success = sum(p.get("success_rate", 0.0) for p in similar_strong_patterns) / len(similar_strong_patterns)
            if avg_similar_success > original_success_rate + 0.1:
                decay_factors.append(0.2)
        
        # 衰退スコア = 因子の合計（最大1.0）
        decay_score = min(1.0, sum(decay_factors))
        return decay_score
    
    def detect_decaying_patterns(
        self,
        patterns: Dict[str, Dict[str, Any]],
        recent_usage_stats: Dict[str, Dict[str, Any]],
        pattern_similarity: Optional[Dict[str, List[str]]] = None,
    ) -> List[Dict[str, Any]]:
        """
        衰退しているパターンを検出
        
        Parameters
        ----------
        patterns : Dict[str, Dict[str, Any]]
            全パターンの辞書
        recent_usage_stats : Dict[str, Dict[str, Any]]
            最近の使用統計（pattern_hash -> {usage_count, success_rate, days_since_last_use}）
        pattern_similarity : Optional[Dict[str, List[str]]]
            パターンの類似度マップ（pattern_hash -> [similar_pattern_hashes]）
        
        Returns
        -------
        List[Dict[str, Any]]
            衰退しているパターンのリスト
        """
        decaying_patterns = []
        
        for pattern_hash, pattern in patterns.items():
            stats = recent_usage_stats.get(pattern_hash, {})
            recent_usage_count = stats.get("usage_count", 0)
            recent_success_rate = stats.get("success_rate", pattern.get("success_rate", 0.0))
            days_since_last_use = stats.get("days_since_last_use", 999)
            
            # 類似パターンを取得
            similar_patterns = []
            if pattern_similarity and pattern_hash in pattern_similarity:
                similar_hashes = pattern_similarity[pattern_hash]
                similar_patterns = [patterns[h] for h in similar_hashes if h in patterns]
            
            # 衰退スコアを計算
            decay_score = self.calculate_decay_score(
                pattern=pattern,
                recent_usage_count=recent_usage_count,
                recent_success_rate=recent_success_rate,
                days_since_last_use=days_since_last_use,
                similar_strong_patterns=similar_patterns,
            )
            
            # 衰退閾値を超えている場合
            if decay_score >= self.decay_threshold:
                decaying_patterns.append({
                    "pattern_hash": pattern_hash,
                    "decay_score": decay_score,
                    "decay_reason": self._determine_decay_reason(
                        recent_usage_count,
                        recent_success_rate,
                        days_since_last_use,
                        similar_patterns,
                    ),
                    "pattern": pattern,
                })
        
        # 衰退スコアでソート
        decaying_patterns.sort(key=lambda x: x.get("decay_score", 0.0), reverse=True)
        return decaying_patterns
    
    def _determine_decay_reason(
        self,
        recent_usage_count: int,
        recent_success_rate: float,
        days_since_last_use: int,
        similar_patterns: List[Dict[str, Any]],
    ) -> str:
        """
        衰退理由を決定
        
        Parameters
        ----------
        recent_usage_count : int
            最近の使用回数
        recent_success_rate : float
            最近の成功率
        days_since_last_use : int
            最後の使用から経過した日数
        similar_patterns : List[Dict[str, Any]]
            類似パターン
        
        Returns
        -------
        str
            衰退理由
        """
        if days_since_last_use > 90:
            return "low_usage"
        elif recent_success_rate < 0.5:
            return "low_success"
        elif similar_patterns:
            return "replaced"
        else:
            return "unknown"
    
    def mark_pattern_as_decayed(
        self,
        pattern_hash: str,
        decay_reason: str,
        final_success_rate: float,
        evolution_logger: Optional[Any] = None,
    ) -> None:
        """
        パターンを衰退としてマーク
        
        Parameters
        ----------
        pattern_hash : str
            パターンハッシュ
        decay_reason : str
            衰退理由
        final_success_rate : float
            最終成功率
        evolution_logger : Optional[Any]
            Pattern Evolution Logger
        """
        if evolution_logger:
            evolution_logger.log_pattern_decay(
                pattern_hash=pattern_hash,
                decay_reason=decay_reason,
                final_success_rate=final_success_rate,
            )
        logger.info(f"[PatternDecay] Pattern marked as decayed: {pattern_hash} (reason: {decay_reason})")

