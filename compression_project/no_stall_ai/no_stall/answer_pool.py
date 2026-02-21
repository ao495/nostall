"""
answer_pool.py
Answer Pool - 回答統合システム（進化アルゴリズム）

Miniからの回答を蓄積し、Good Patternを活用して2つを選び、統合する
"""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timezone
from collections import deque
import logging

logger = logging.getLogger("answer_pool")


class AnswerPool:
    """
    回答プール（Answer Pool）
    
    Miniからの回答を蓄積し、Good Patternを活用して2つを選ぶ
    """
    
    def __init__(
        self,
        max_size: int = 50,
        service_type_filter: Optional[str] = None
    ):
        """
        Parameters
        ----------
        max_size : int
            最大保持数（デフォルト: 50）
        service_type_filter : str, optional
            Service Typeでフィルタ（Noneの場合は全Service Type）
        """
        self.max_size = max_size
        self.service_type_filter = service_type_filter
        self.answers: deque = deque(maxlen=max_size)
        self.pattern_registry = None
        
        # Pattern Registryを初期化
        try:
            from .pattern_registry import PatternRegistry
            self.pattern_registry = PatternRegistry()
        except ImportError:
            logger.warning("[AnswerPool] Pattern Registry not available")
    
    def add_answer(
        self,
        answer: Dict[str, Any],
        mini_id: str,
        service_type: Optional[str] = None,
        instance_id: Optional[str] = None,
        confidence: float = 1.0,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        回答をプールに追加
        
        Parameters
        ----------
        answer : Dict[str, Any]
            回答データ
        mini_id : str
            Mini ID
        service_type : str, optional
            Service Type
        instance_id : str, optional
            Instance ID
        confidence : float
            信頼度（0.0-1.0）
        metadata : Dict[str, Any], optional
            メタデータ
        """
        # Service Typeフィルタ
        if self.service_type_filter and service_type != self.service_type_filter:
            return
        
        entry = {
            "answer": answer,
            "mini_id": mini_id,
            "service_type": service_type,
            "instance_id": instance_id,
            "confidence": confidence,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "metadata": metadata or {}
        }
        
        self.answers.append(entry)
        logger.debug(f"[AnswerPool] Added answer from {mini_id} (service_type={service_type})")
    
    def _get_good_pattern_weight(self, mini_id: str, answer: Dict[str, Any]) -> float:
        """
        Good Patternの重みを取得
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        answer : Dict[str, Any]
            回答データ
        
        Returns
        -------
        float
            Good Pattern重み（0.0-1.0）
        """
        if not self.pattern_registry:
            return 0.5  # デフォルト
        
        try:
            # 回答からパターンを抽出
            step_sequence = answer.get("data", {}).get("steps", [])
            if not step_sequence:
                return 0.5
            
            # Pattern RegistryからGood Patternを取得
            good_patterns = self.pattern_registry.get_good_patterns()
            
            # パターンマッチング（簡易版）
            for pattern in good_patterns:
                pattern_steps = pattern.get("step_sequence", [])
                if len(pattern_steps) > 0 and pattern_steps[0] in step_sequence:
                    success_rate = pattern.get("success_rate", 0.5)
                    return success_rate
            
            return 0.5
        except Exception as e:
            logger.debug(f"[AnswerPool] Failed to get Good Pattern weight: {e}")
            return 0.5
    
    def _calculate_answer_score(
        self,
        entry: Dict[str, Any],
        elo_rating: Optional[float] = None
    ) -> float:
        """
        回答のスコアを計算
        
        Parameters
        ----------
        entry : Dict[str, Any]
            回答エントリ
        elo_rating : float, optional
            ELOレーティング
        
        Returns
        -------
        float
            スコア（0.0-1.0）
        """
        base_score = entry.get("confidence", 0.5)
        
        # Good Pattern重み
        good_pattern_weight = self._get_good_pattern_weight(
            entry.get("mini_id", ""),
            entry.get("answer", {})
        )
        
        # ELOレーティング重み（正規化: 1000-2000 → 0.0-1.0）
        elo_weight = 0.5
        if elo_rating:
            elo_weight = max(0.0, min(1.0, (elo_rating - 1000.0) / 1000.0))
        
        # 統合スコア
        score = (
            base_score * 0.4 +
            good_pattern_weight * 0.4 +
            elo_weight * 0.2
        )
        
        return score
    
    def pick_two(
        self,
        elo_ratings: Optional[Dict[str, float]] = None,
        exclude_mini_ids: Optional[List[str]] = None
    ) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """
        2つの回答を選ぶ（Good Pattern重み付きランダム）
        
        Parameters
        ----------
        elo_ratings : Dict[str, float], optional
            ELOレーティングマップ
        exclude_mini_ids : List[str], optional
            除外するMini IDリスト
        
        Returns
        -------
        Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]
            選ばれた2つの回答（見つからない場合はNone）
        """
        if len(self.answers) < 2:
            logger.warning("[AnswerPool] Not enough answers to pick two")
            return None, None
        
        # 除外リスト
        exclude = set(exclude_mini_ids or [])
        
        # スコアを計算
        scored_answers = []
        for entry in self.answers:
            mini_id = entry.get("mini_id", "")
            if mini_id in exclude:
                continue
            
            elo = elo_ratings.get(mini_id) if elo_ratings else None
            score = self._calculate_answer_score(entry, elo)
            
            scored_answers.append((score, entry))
        
        if len(scored_answers) < 2:
            logger.warning("[AnswerPool] Not enough valid answers after filtering")
            return None, None
        
        # スコアでソート
        scored_answers.sort(key=lambda x: x[0], reverse=True)
        
        # 重み付きランダム選択
        # 上位30%から1つ、全体から1つを選ぶ
        top_count = max(1, int(len(scored_answers) * 0.3))
        top_group = scored_answers[:top_count]
        all_group = scored_answers
        
        # 1つ目: 上位グループから重み付きランダム
        weights_1 = [s[0] for s in top_group]
        total_weight_1 = sum(weights_1)
        if total_weight_1 > 0:
            r1 = random.random() * total_weight_1
            cumsum = 0
            for i, w in enumerate(weights_1):
                cumsum += w
                if r1 <= cumsum:
                    answer1 = top_group[i][1]
                    break
            else:
                answer1 = top_group[0][1]
        else:
            answer1 = top_group[0][1]
        
        # 2つ目: 全体から重み付きランダム（1つ目と異なるものを選ぶ）
        remaining = [s for s in all_group if s[1] != answer1]
        if not remaining:
            remaining = all_group
        
        weights_2 = [s[0] for s in remaining]
        total_weight_2 = sum(weights_2)
        if total_weight_2 > 0:
            r2 = random.random() * total_weight_2
            cumsum = 0
            for i, w in enumerate(weights_2):
                cumsum += w
                if r2 <= cumsum:
                    answer2 = remaining[i][1]
                    break
            else:
                answer2 = remaining[0][1]
        else:
            answer2 = remaining[0][1]
        
        logger.info(
            f"[AnswerPool] Picked 2 answers: "
            f"{answer1.get('mini_id')} (score={self._calculate_answer_score(answer1, elo_ratings.get(answer1.get('mini_id')) if elo_ratings else None):.2f}), "
            f"{answer2.get('mini_id')} (score={self._calculate_answer_score(answer2, elo_ratings.get(answer2.get('mini_id')) if elo_ratings else None):.2f})"
        )
        
        return answer1, answer2
    
    def get_recent_answers(
        self,
        limit: int = 10,
        service_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        最近の回答を取得
        
        Parameters
        ----------
        limit : int
            取得数
        service_type : str, optional
            Service Typeでフィルタ
        
        Returns
        -------
        List[Dict[str, Any]]
            回答リスト
        """
        answers = list(self.answers)
        
        if service_type:
            answers = [a for a in answers if a.get("service_type") == service_type]
        
        return answers[-limit:]
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        統計情報を取得
        
        Returns
        -------
        Dict[str, Any]
            統計情報
        """
        if not self.answers:
            return {
                "total": 0,
                "by_service_type": {},
                "avg_confidence": 0.0
            }
        
        by_service_type = {}
        total_confidence = 0.0
        
        for entry in self.answers:
            service_type = entry.get("service_type", "unknown")
            by_service_type[service_type] = by_service_type.get(service_type, 0) + 1
            total_confidence += entry.get("confidence", 0.0)
        
        return {
            "total": len(self.answers),
            "by_service_type": by_service_type,
            "avg_confidence": total_confidence / len(self.answers) if self.answers else 0.0
        }


# グローバルAnswerPoolインスタンス（Service Type別）
_answer_pools: Dict[str, AnswerPool] = {}


def get_answer_pool(service_type: Optional[str] = None) -> AnswerPool:
    """
    AnswerPoolインスタンスを取得（シングルトン）
    
    Parameters
    ----------
    service_type : str, optional
        Service Type（Noneの場合は全Service Type用）
    
    Returns
    -------
    AnswerPool
        AnswerPoolインスタンス
    """
    key = service_type or "global"
    
    if key not in _answer_pools:
        _answer_pools[key] = AnswerPool(
            max_size=50,
            service_type_filter=service_type
        )
    
    return _answer_pools[key]

