"""
experience_curve_core.py
ExperienceCurve コアエンジン

Mini単体スコア、Mini×Miniシナジースコア、戦略スコアを管理・更新する。
"""
from __future__ import annotations

import logging
from typing import Dict, Any, List, Optional, Tuple
from collections import defaultdict
from datetime import datetime

from .experience_logger import ExperienceLogger

logger = logging.getLogger("experience_curve")


class ExperienceCurveCore:
    """経験から学習するコアエンジン"""
    
    def __init__(self, logger: Optional[ExperienceLogger] = None):
        """
        Parameters
        ----------
        logger : Optional[ExperienceLogger]
            ExperienceLoggerインスタンス（Noneの場合は自動作成）
        """
        self.logger = logger or ExperienceLogger()
        
        # スコアキャッシュ
        self.mini_scores: Dict[str, Dict[str, float]] = defaultdict(dict)  # {mini_name: {task_type: score}}
        self.synergy_scores: Dict[Tuple[str, str], float] = defaultdict(float)  # {(mini1, mini2): score}
        self.strategy_scores: Dict[str, Dict[str, float]] = defaultdict(dict)  # {strategy: {task_type: score}}
        
        # 移動平均のための履歴
        self.mini_history: Dict[str, List[float]] = defaultdict(list)
        self.synergy_history: Dict[Tuple[str, str], List[float]] = defaultdict(list)
        self.strategy_history: Dict[str, List[float]] = defaultdict(list)
    
    def update_from_logs(self, limit: int = 1000) -> Dict[str, int]:
        """
        ログから経験を読み込んでスコアを更新
        
        Parameters
        ----------
        limit : int
            読み込むログの最大件数
        
        Returns
        -------
        Dict[str, int]
            {"updated_minis": int, "updated_synergies": int, "updated_strategies": int}
        """
        logs = self.logger.load_recent_logs(limit=limit)
        
        updated_counts = {
            "updated_minis": 0,
            "updated_synergies": 0,
            "updated_strategies": 0,
        }
        
        for log_entry in logs:
            # 品質評価があるもののみ処理
            quality = log_entry.get("final_decision_quality")
            if not quality:
                continue
            
            # タスクタイプを抽出（簡易的にtask_summaryから）
            task_summary = log_entry.get("task_summary", "")
            task_type = self._extract_task_type(task_summary)
            
            # 成功/失敗の判定
            success = self._is_success(quality)
            
            # 各Miniのスコアを更新
            per_mini = log_entry.get("per_mini", [])
            used_minis = log_entry.get("used_minis", [])
            integration_strategy = log_entry.get("integration_strategy", "")
            
            # Mini単体スコア更新
            for mini_result in per_mini:
                mini_name = mini_result.get("name")
                if mini_name:
                    self._update_mini_score(
                        mini_name, task_type, success,
                        confidence=mini_result.get("confidence", 0.5)
                    )
                    updated_counts["updated_minis"] += 1
            
            # シナジースコア更新（2つ以上のMiniが使われた場合）
            if len(used_minis) >= 2:
                for i, mini1 in enumerate(used_minis):
                    for mini2 in used_minis[i+1:]:
                        pair = tuple(sorted([mini1, mini2]))
                        self._update_synergy_score(pair, success)
                        updated_counts["updated_synergies"] += 1
            
            # 戦略スコア更新
            if integration_strategy:
                self._update_strategy_score(integration_strategy, task_type, success)
                updated_counts["updated_strategies"] += 1
        
        logger.info(
            f"[ExperienceCurve] Updated scores: "
            f"minis={updated_counts['updated_minis']}, "
            f"synergies={updated_counts['updated_synergies']}, "
            f"strategies={updated_counts['updated_strategies']}"
        )
        
        return updated_counts
    
    def _extract_task_type(self, task_summary: str) -> str:
        """タスクサマリーからタスクタイプを抽出"""
        task_lower = task_summary.lower()
        
        # キーワードベースの分類
        if "要約" in task_summary or "summarize" in task_lower:
            return "summarize"
        elif "修正" in task_summary or "fix" in task_lower:
            return "fix"
        elif "生成" in task_summary or "generate" in task_lower:
            return "generate"
        elif "分析" in task_summary or "analyze" in task_lower:
            return "analyze"
        elif "チェック" in task_summary or "check" in task_lower:
            return "check"
        else:
            return "general"
    
    def _is_success(self, quality: str) -> bool:
        """品質評価から成功/失敗を判定"""
        quality_lower = quality.lower()
        if "success" in quality_lower or "good" in quality_lower:
            return True
        elif "failure" in quality_lower or "bad" in quality_lower:
            return False
        elif "partial" in quality_lower:
            return False  # 部分的な成功は失敗として扱う（厳しめ）
        else:
            return False  # 不明な場合は失敗として扱う
    
    def _update_mini_score(
        self,
        mini_name: str,
        task_type: str,
        success: bool,
        confidence: float = 0.5,
        alpha: float = 0.1,  # 学習率
    ):
        """Mini単体スコアを更新（移動平均）"""
        # 現在のスコアを取得
        current_score = self.mini_scores[mini_name].get(task_type, 0.5)
        
        # 成功時は信頼度を重みとして使用、失敗時は0.0
        target_score = confidence if success else 0.0
        
        # 移動平均で更新
        new_score = (1 - alpha) * current_score + alpha * target_score
        
        self.mini_scores[mini_name][task_type] = new_score
        
        # 履歴に追加
        self.mini_history[mini_name].append(new_score)
        if len(self.mini_history[mini_name]) > 100:
            self.mini_history[mini_name] = self.mini_history[mini_name][-100:]
    
    def _update_synergy_score(
        self,
        pair: Tuple[str, str],
        success: bool,
        alpha: float = 0.1,
    ):
        """Mini×Miniシナジースコアを更新"""
        current_score = self.synergy_scores[pair]
        target_score = 1.0 if success else 0.0
        
        new_score = (1 - alpha) * current_score + alpha * target_score
        self.synergy_scores[pair] = new_score
        
        # 履歴に追加
        self.synergy_history[pair].append(new_score)
        if len(self.synergy_history[pair]) > 100:
            self.synergy_history[pair] = self.synergy_history[pair][-100:]
    
    def _update_strategy_score(
        self,
        strategy: str,
        task_type: str,
        success: bool,
        alpha: float = 0.1,
    ):
        """戦略スコアを更新"""
        current_score = self.strategy_scores[strategy].get(task_type, 0.5)
        target_score = 1.0 if success else 0.0
        
        new_score = (1 - alpha) * current_score + alpha * target_score
        self.strategy_scores[strategy][task_type] = new_score
        
        # 履歴に追加
        key = f"{strategy}:{task_type}"
        self.strategy_history[key].append(new_score)
        if len(self.strategy_history[key]) > 100:
            self.strategy_history[key] = self.strategy_history[key][-100:]
    
    def get_mini_score(self, mini_name: str, task_type: str = "general") -> float:
        """Miniのスコアを取得"""
        return self.mini_scores[mini_name].get(task_type, 0.5)
    
    def get_synergy_score(self, mini1: str, mini2: str) -> float:
        """Mini×Miniのシナジースコアを取得"""
        pair = tuple(sorted([mini1, mini2]))
        return self.synergy_scores.get(pair, 0.5)
    
    def get_strategy_score(self, strategy: str, task_type: str = "general") -> float:
        """戦略スコアを取得"""
        return self.strategy_scores[strategy].get(task_type, 0.5)
    
    def rank_minis(
        self,
        task_type: str,
        candidate_minis: List[str],
        consider_synergy: bool = True,
    ) -> List[Tuple[str, float]]:
        """
        Miniをスコア順にランク付け
        
        Parameters
        ----------
        task_type : str
            タスクタイプ
        candidate_minis : List[str]
            候補Miniのリスト
        consider_synergy : bool
            シナジースコアを考慮するか
        
        Returns
        -------
        List[Tuple[str, float]]
            (Mini名, スコア)のリスト（スコア降順）
        """
        scores = []
        
        for mini in candidate_minis:
            base_score = self.get_mini_score(mini, task_type)
            
            # シナジースコアを考慮（候補内の他のMiniとの平均）
            if consider_synergy and len(candidate_minis) > 1:
                synergy_bonus = 0.0
                synergy_count = 0
                
                for other_mini in candidate_minis:
                    if other_mini != mini:
                        synergy = self.get_synergy_score(mini, other_mini)
                        synergy_bonus += synergy
                        synergy_count += 1
                
                if synergy_count > 0:
                    avg_synergy = synergy_bonus / synergy_count
                    # シナジーボーナス: 最大0.2点
                    base_score += (avg_synergy - 0.5) * 0.4
            
            scores.append((mini, base_score))
        
        # スコア降順でソート
        scores.sort(key=lambda x: x[1], reverse=True)
        
        return scores
    
    def recommend_strategy(
        self,
        task_type: str,
        available_strategies: List[str],
    ) -> Optional[str]:
        """
        タスクタイプに最適な統合戦略を推薦
        
        Parameters
        ----------
        task_type : str
            タスクタイプ
        available_strategies : List[str]
            利用可能な戦略のリスト
        
        Returns
        -------
        Optional[str]
            推薦戦略（見つからない場合はNone）
        """
        if not available_strategies:
            return None
        
        best_strategy = None
        best_score = -1.0
        
        for strategy in available_strategies:
            score = self.get_strategy_score(strategy, task_type)
            if score > best_score:
                best_score = score
                best_strategy = strategy
        
        return best_strategy if best_score > 0.0 else None



