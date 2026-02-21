"""
mini_scorer.py
Toolformer-style Mini Scorer - Mini自動選択スコアラー

Mini の適性をスコアリングして自動選択を最適化
"""
from __future__ import annotations

from typing import Dict, Any, List, Optional
from collections import defaultdict
from datetime import datetime, timezone, timedelta
import logging

logger = logging.getLogger("mini_scorer")


class MiniScorer:
    """
    ToolformerスタイルのMiniスコアラー
    
    Mini の適性を複数の因子からスコアリング
    """
    
    # プリセット定義（チューニング済み）
    PRESETS = {
        "conservative": {
            "w1": 0.45,  # 類似タスク成功率を最重視（安定性優先）
            "w2": 0.15,  # 経験値は控えめ（新Miniに厳しめ）
            "w3": 0.30,  # パターンマッチを重視（既存パターン優先）
            "w4": 0.10,  # 最近のパフォーマンスは控えめ（一貫性重視）
            "description": "安定志向：成功率とパターンマッチを重視し、新Miniには厳しめ",
        },
        "explore": {
            "w1": 0.20,  # 類似タスク成功率は控えめ（冒険を許容）
            "w2": 0.35,  # 経験値を重視（成長中のMiniを評価）
            "w3": 0.15,  # パターンマッチは控えめ（新しいルートを探索）
            "w4": 0.30,  # 最近のパフォーマンスを重視（調子の良いMiniを優先）
            "description": "冒険志向：経験値と最近の調子を重視し、新しいルートを探索",
        },
        "train": {
            "w1": 0.25,  # 成功率も考慮
            "w2": 0.40,  # 経験値を特に重視（育成モード）
            "w3": 0.20,  # パターンマッチも考慮
            "w4": 0.15,  # 最近のパフォーマンスは控えめ
            "description": "育成志向：特定Miniの経験値を重視し、成長を促進",
        },
        "balanced": {
            "w1": 0.30,  # バランス型
            "w2": 0.25,
            "w3": 0.25,
            "w4": 0.20,
            "description": "バランス型：すべての因子を均等に考慮",
        },
    }
    
    def __init__(
        self,
        w1: float = 0.3,  # 類似タスクでの成功率
        w2: float = 0.25,  # Mini経験値
        w3: float = 0.25,  # パターンマッチスコア
        w4: float = 0.2,  # 最近のパフォーマンス
        preset: Optional[str] = None,
        train_mini: Optional[str] = None,
    ):
        """
        Parameters
        ----------
        w1 : float
            類似タスク成功率の重み
        w2 : float
            Mini経験値の重み
        w3 : float
            パターンマッチスコアの重み
        w4 : float
            最近のパフォーマンスの重み
        preset : Optional[str]
            プリセット名（"conservative", "explore", "train"）
        train_mini : Optional[str]
            育成対象のMini名（train プリセット使用時）
        """
        if preset and preset in self.PRESETS:
            preset_weights = self.PRESETS[preset]
            self.w1 = preset_weights["w1"]
            self.w2 = preset_weights["w2"]
            self.w3 = preset_weights["w3"]
            self.w4 = preset_weights["w4"]
        else:
            self.w1 = w1
            self.w2 = w2
            self.w3 = w3
            self.w4 = w4
        
        self.preset = preset
        self.train_mini = train_mini
        
        # HSA Memory の初期化（長期傾向ブースト用）
        self._hsa_memory = None
        try:
            from .hsa_memory import HSAMemory
            self._hsa_memory = HSAMemory()
            logger.info("[MiniScorer] HSA Memory enabled")
        except ImportError:
            logger.warning("[MiniScorer] HSA Memory not available")
        
        # 重みの合計が1.0になるように正規化
        total = self.w1 + self.w2 + self.w3 + self.w4
        if total > 0:
            self.w1 /= total
            self.w2 /= total
            self.w3 /= total
            self.w4 /= total
    
    def score_mini(
        self,
        mini_name: str,
        task_type: str,
        task_metadata: Dict[str, Any],
        available_minis: List[str],
        loops: List[Dict[str, Any]],
        patterns: List[Dict[str, Any]],
        experience_scores: Optional[Dict[str, float]] = None,
    ) -> float:
        """
        Mini のスコアを計算
        
        Parameters
        ----------
        mini_name : str
            Mini 名
        task_type : str
            タスクタイプ
        task_metadata : Dict[str, Any]
            タスクメタデータ
        available_minis : List[str]
            利用可能なMiniのリスト
        loops : List[Dict[str, Any]]
            過去のループ実行結果
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        experience_scores : Optional[Dict[str, float]]
            Mini ごとの経験値スコア（事前計算済み）
        
        Returns
        -------
        float
            スコア（0.0-1.0、高いほど適性が高い）
        """
        # 因子1: 類似タスクでの成功率
        similar_task_score = self._calculate_similar_task_success_rate(
            mini_name, task_type, task_metadata, loops
        )
        
        # 因子2: Mini経験値スコア
        experience_score = self._calculate_experience_score(
            mini_name, experience_scores, loops
        )
        
        # 因子3: パターンマッチスコア
        pattern_match_score = self._calculate_pattern_match_score(
            mini_name, task_type, task_metadata, patterns
        )
        
        # 因子4: 最近のパフォーマンス
        recency_score = self._calculate_recency_score(
            mini_name, loops
        )
        
        # 育成モード：特定のMiniにバイアスをかける
        train_bonus = 0.0
        if self.train_mini and mini_name.lower() == self.train_mini.lower():
            train_bonus = 0.2  # 20%のボーナス
        
        # HSA Memory から長期傾向を取得（w5, w6 として追加）
        hsa_boost = 0.0
        if self._hsa_memory:
            try:
                task_type = task_metadata.get("task_type", "")
                if task_type:
                    trend = self._hsa_memory.get_mini_trend_for_scorer(
                        mini_name=mini_name,
                        task_type=task_type,
                        days=30,
                    )
                    
                    # 長期成功率と安定度をスコアに反映
                    w5 = 0.15  # 長期成功率の重み
                    w6 = 0.10  # 安定度の重み
                    
                    long_term_success = trend.get("long_term_success", 0.0)
                    stability = trend.get("stability", 0.0)
                    
                    hsa_boost = w5 * long_term_success + w6 * stability
                    
                    logger.debug(
                        f"[MiniScorer] HSA boost for {mini_name}: "
                        f"long_term={long_term_success:.2f}, stability={stability:.2f}, boost={hsa_boost:.2f}"
                    )
            except Exception as e:
                logger.warning(f"[MiniScorer] Failed to get HSA trend: {e}")
        
        # 重み付き合計
        total_score = (
            self.w1 * similar_task_score +
            self.w2 * experience_score +
            self.w3 * pattern_match_score +
            self.w4 * recency_score +
            train_bonus +
            hsa_boost
        )
        
        logger.debug(
            f"[MiniScorer] {mini_name} score: "
            f"similar={similar_task_score:.2f}, "
            f"exp={experience_score:.2f}, "
            f"pattern={pattern_match_score:.2f}, "
            f"recency={recency_score:.2f}, "
            f"total={total_score:.2f}"
        )
        
        return min(1.0, max(0.0, total_score))
    
    def _calculate_similar_task_success_rate(
        self,
        mini_name: str,
        task_type: str,
        task_metadata: Dict[str, Any],
        loops: List[Dict[str, Any]],
    ) -> float:
        """
        類似タスクでの成功率を計算
        
        Parameters
        ----------
        mini_name : str
            Mini 名
        task_type : str
            タスクタイプ
        task_metadata : Dict[str, Any]
            タスクメタデータ
        loops : List[Dict[str, Any]]
            過去のループ実行結果
        
        Returns
        -------
        float
            成功率（0.0-1.0）
        """
        # 類似タスクを特定
        similar_loops = []
        for loop in loops:
            loop_task_type = loop.get("task_type", "")
            loop_metadata = loop.get("metadata", {})
            
            # タスクタイプが同じ
            if loop_task_type == task_type:
                similar_loops.append(loop)
            # メタデータのキーワードが一致
            elif self._are_metadata_similar(task_metadata, loop_metadata):
                similar_loops.append(loop)
        
        if not similar_loops:
            return 0.5  # データがない場合は中立的なスコア
        
        # このMiniが使われたループをフィルタ
        mini_loops = []
        for loop in similar_loops:
            steps = loop.get("steps", [])
            if any(step.get("mini", "").lower() == mini_name.lower() for step in steps):
                mini_loops.append(loop)
        
        if not mini_loops:
            return 0.3  # このMiniが使われたことがない
        
        # 成功率を計算
        success_count = sum(
            1 for loop in mini_loops
            if loop.get("status", loop.get("final_status")) == "done"
        )
        success_rate = success_count / len(mini_loops)
        
        return success_rate
    
    def _are_metadata_similar(
        self,
        metadata1: Dict[str, Any],
        metadata2: Dict[str, Any],
    ) -> bool:
        """
        メタデータが類似しているかチェック
        
        Parameters
        ----------
        metadata1 : Dict[str, Any]
            メタデータ1
        metadata2 : Dict[str, Any]
            メタデータ2
        
        Returns
        -------
        bool
            類似しているかどうか
        """
        # キーワードを抽出
        keywords1 = self._extract_keywords(metadata1)
        keywords2 = self._extract_keywords(metadata2)
        
        # 共通キーワードがあるかチェック
        common = set(keywords1) & set(keywords2)
        return len(common) > 0
    
    def _extract_keywords(self, metadata: Dict[str, Any]) -> List[str]:
        """
        メタデータからキーワードを抽出
        
        Parameters
        ----------
        metadata : Dict[str, Any]
            メタデータ
        
        Returns
        -------
        List[str]
            キーワードのリスト
        """
        keywords = []
        for key, value in metadata.items():
            if isinstance(value, str):
                keywords.append(value.lower())
            elif isinstance(value, (int, float)):
                keywords.append(str(value))
            elif isinstance(value, list):
                keywords.extend([str(v).lower() for v in value if isinstance(v, str)])
        
        return keywords
    
    def _calculate_experience_score(
        self,
        mini_name: str,
        experience_scores: Optional[Dict[str, float]],
        loops: List[Dict[str, Any]],
    ) -> float:
        """
        Mini経験値スコアを計算
        
        Parameters
        ----------
        mini_name : str
            Mini 名
        experience_scores : Optional[Dict[str, float]]
            事前計算済みの経験値スコア
        loops : List[Dict[str, Any]]
            過去のループ実行結果
        
        Returns
        -------
        float
            経験値スコア（0.0-1.0）
        """
        if experience_scores and mini_name in experience_scores:
            # 正規化（経験値が高いほどスコアが高い）
            max_exp = max(experience_scores.values()) if experience_scores.values() else 1.0
            if max_exp > 0:
                return min(1.0, experience_scores[mini_name] / max_exp)
        
        # フォールバック：ループから直接計算
        mini_step_count = 0
        for loop in loops:
            steps = loop.get("steps", [])
            mini_step_count += sum(
                1 for step in steps
                if step.get("mini", "").lower() == mini_name.lower()
            )
        
        # ステップ数から経験値スコアを推定（簡易版）
        if mini_step_count > 100:
            return 1.0
        elif mini_step_count > 50:
            return 0.8
        elif mini_step_count > 20:
            return 0.6
        elif mini_step_count > 10:
            return 0.4
        else:
            return 0.2
    
    def _calculate_pattern_match_score(
        self,
        mini_name: str,
        task_type: str,
        task_metadata: Dict[str, Any],
        patterns: List[Dict[str, Any]],
    ) -> float:
        """
        パターンマッチスコアを計算
        
        Parameters
        ----------
        mini_name : str
            Mini 名
        task_type : str
            タスクタイプ
        task_metadata : Dict[str, Any]
            タスクメタデータ
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        
        Returns
        -------
        float
            パターンマッチスコア（0.0-1.0）
        """
        # このMiniが関わったGood Patternを検索
        relevant_patterns = []
        for pattern in patterns:
            step_sequence = pattern.get("step_sequence", [])
            if mini_name.lower() in [s.lower() for s in step_sequence]:
                # タスクタイプが一致するかチェック
                metadata = pattern.get("metadata", {})
                task_types = metadata.get("task_types", [])
                if task_type in task_types or "*" in task_types:
                    relevant_patterns.append(pattern)
        
        if not relevant_patterns:
            return 0.3  # 関連パターンがない
        
        # パターンの品質スコアを計算
        total_score = 0.0
        total_weight = 0.0
        
        for pattern in relevant_patterns:
            success_rate = pattern.get("success_rate", 0.0)
            confidence = pattern.get("avg_confidence", 0.0)
            pattern_score = success_rate * confidence
            
            weight = pattern.get("execution_count", 1)
            total_score += pattern_score * weight
            total_weight += weight
        
        if total_weight > 0:
            avg_score = total_score / total_weight
            return min(1.0, avg_score)
        
        return 0.5
    
    def _calculate_recency_score(
        self,
        mini_name: str,
        loops: List[Dict[str, Any]],
        days: int = 7,
    ) -> float:
        """
        最近のパフォーマンススコアを計算
        
        Parameters
        ----------
        mini_name : str
            Mini 名
        loops : List[Dict[str, Any]]
            過去のループ実行結果
        days : int
            最近の日数（デフォルト: 7日）
        
        Returns
        -------
        float
            最近のパフォーマンススコア（0.0-1.0）
        """
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)
        
        recent_loops = []
        for loop in loops:
            timestamp_str = loop.get("timestamp", "")
            if not timestamp_str:
                continue
            
            try:
                timestamp = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
                if timestamp >= cutoff_date:
                    recent_loops.append(loop)
            except:
                continue
        
        if not recent_loops:
            return 0.5  # 最近のデータがない
        
        # このMiniが使われた最近のループをフィルタ
        mini_recent_loops = []
        for loop in recent_loops:
            steps = loop.get("steps", [])
            if any(step.get("mini", "").lower() == mini_name.lower() for step in steps):
                mini_recent_loops.append(loop)
        
        if not mini_recent_loops:
            return 0.3  # 最近使われていない
        
        # 最近の成功率を計算
        success_count = sum(
            1 for loop in mini_recent_loops
            if loop.get("status", loop.get("final_status")) == "done"
        )
        success_rate = success_count / len(mini_recent_loops)
        
        return success_rate
    
    def rank_minis(
        self,
        task_type: str,
        task_metadata: Dict[str, Any],
        available_minis: List[str],
        loops: List[Dict[str, Any]],
        patterns: List[Dict[str, Any]],
        experience_scores: Optional[Dict[str, float]] = None,
        top_k: Optional[int] = None,
        step: Optional[Any] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Mini をスコア順にランキング
        
        Parameters
        ----------
        task_type : str
            タスクタイプ
        task_metadata : Dict[str, Any]
            タスクメタデータ
        available_minis : List[str]
            利用可能なMiniのリスト
        loops : List[Dict[str, Any]]
            過去のループ実行結果
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        experience_scores : Optional[Dict[str, float]]
            Mini ごとの経験値スコア
        top_k : Optional[int]
            上位K件を返す（None の場合は全て）
        
        Returns
        -------
        List[tuple[str, float]]
            (Mini名, スコア) のリスト（スコア降順）
        """
        scores = []
        for mini_name in available_minis:
            score = self.score_mini(
                mini_name=mini_name,
                task_type=task_type,
                task_metadata=task_metadata,
                available_minis=available_minis,
                loops=loops,
                patterns=patterns,
                experience_scores=experience_scores,
            )
            scores.append({
                "mini_name": mini_name,
                "score": score,
                "meta": {
                    "task_type": task_type,
                    "step_id": step.id if step else None,
                }
            })
        
        # スコアでソート
        scores.sort(key=lambda x: x["score"], reverse=True)
        
        if top_k:
            return scores[:top_k]
        
        return scores

