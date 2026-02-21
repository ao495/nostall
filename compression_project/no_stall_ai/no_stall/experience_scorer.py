"""
experience_scorer.py
Experience Scorer - 経験値スコアリングシステム

NoStall の成長を数値化する
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from collections import defaultdict
import logging

logger = logging.getLogger("experience_scorer")


class ExperienceScorer:
    """
    経験値スコアリングシステム
    
    経験値 = (ステップ削減量 + パターン使用率改善 + 成功率改善)
    """
    
    def __init__(self, log_dir: str = "loop_logs", score_file: str = "experience_scores.json"):
        """
        Parameters
        ----------
        log_dir : str
            ログディレクトリ
        score_file : str
            スコアファイル名
        """
        self.log_dir = Path(log_dir)
        self.score_file = self.log_dir / score_file
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.scores: Dict[str, Dict[str, Any]] = {}
        self._load()
    
    def _load(self) -> None:
        """スコアを読み込む"""
        if self.score_file.exists():
            try:
                with open(self.score_file, "r", encoding="utf-8") as f:
                    self.scores = json.load(f)
                logger.info(f"[ExperienceScorer] Loaded scores for {len(self.scores)} entities")
            except Exception as e:
                logger.error(f"[ExperienceScorer] Failed to load scores: {e}")
                self.scores = {}
        else:
            self.scores = {}
    
    def _save(self) -> None:
        """スコアを保存"""
        try:
            with open(self.score_file, "w", encoding="utf-8") as f:
                json.dump(self.scores, f, indent=2, ensure_ascii=False)
            logger.info(f"[ExperienceScorer] Saved scores for {len(self.scores)} entities")
        except Exception as e:
            logger.error(f"[ExperienceScorer] Failed to save scores: {e}")
    
    def calculate_experience_score(
        self,
        step_reduction: float,
        pattern_usage_improvement: float,
        success_rate_improvement: float,
    ) -> float:
        """
        経験値スコアを計算
        
        Parameters
        ----------
        step_reduction : float
            ステップ削減量（%）
        pattern_usage_improvement : float
            パターン使用率改善（%）
        success_rate_improvement : float
            成功率改善（%）
        
        Returns
        -------
        float
            経験値スコア
        """
        # 重み付け: ステップ削減 40%, パターン使用率改善 30%, 成功率改善 30%
        score = (
            step_reduction * 0.4 +
            pattern_usage_improvement * 0.3 +
            success_rate_improvement * 0.3
        )
        return max(0.0, score)  # 負の値は0に
    
    def update_task_experience(
        self,
        task_type: str,
        early_runs: List[Dict[str, Any]],
        late_runs: List[Dict[str, Any]],
    ) -> float:
        """
        タスクタイプの経験値を更新
        
        Parameters
        ----------
        task_type : str
            タスクタイプ
        early_runs : List[Dict[str, Any]]
            初期のループ実行結果
        late_runs : List[Dict[str, Any]]
            後期のループ実行結果
        
        Returns
        -------
        float
            経験値スコア
        """
        if not early_runs or not late_runs:
            return 0.0
        
        # ステップ数の変化
        early_avg_steps = sum(r.get("step_count", r.get("iterations", 0)) for r in early_runs) / len(early_runs)
        late_avg_steps = sum(r.get("step_count", r.get("iterations", 0)) for r in late_runs) / len(late_runs)
        step_reduction = ((early_avg_steps - late_avg_steps) / early_avg_steps) * 100 if early_avg_steps > 0 else 0.0
        
        # パターン使用率の変化
        early_pattern_usage = self._calculate_pattern_usage_rate(early_runs)
        late_pattern_usage = self._calculate_pattern_usage_rate(late_runs)
        pattern_usage_improvement = late_pattern_usage - early_pattern_usage
        
        # 成功率の変化
        early_success_rate = sum(1 for r in early_runs if r.get("status", r.get("final_status")) == "done") / len(early_runs)
        late_success_rate = sum(1 for r in late_runs if r.get("status", r.get("final_status")) == "done") / len(late_runs)
        success_rate_improvement = (late_success_rate - early_success_rate) * 100
        
        # 経験値スコアを計算
        experience_score = self.calculate_experience_score(
            step_reduction,
            pattern_usage_improvement,
            success_rate_improvement
        )
        
        # スコアを更新
        if task_type not in self.scores:
            self.scores[task_type] = {
                "total_experience": 0.0,
                "run_count": 0,
                "history": [],
            }
        
        self.scores[task_type]["total_experience"] += experience_score
        self.scores[task_type]["run_count"] += len(late_runs)
        self.scores[task_type]["history"].append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "experience_gained": experience_score,
            "step_reduction": step_reduction,
            "pattern_usage_improvement": pattern_usage_improvement,
            "success_rate_improvement": success_rate_improvement,
        })
        
        self._save()
        return experience_score
    
    def _calculate_pattern_usage_rate(self, runs: List[Dict[str, Any]]) -> float:
        """
        ループ実行結果からパターン使用率を計算
        
        Parameters
        ----------
        runs : List[Dict[str, Any]]
            ループ実行結果のリスト
        
        Returns
        -------
        float
            パターン使用率（%）
        """
        total_pattern_applied = 0
        total_steps = 0
        
        for run in runs:
            steps = run.get("steps", [])
            for step in steps:
                total_steps += 1
                if step.get("pattern_applied", False):
                    total_pattern_applied += 1
        
        return (total_pattern_applied / total_steps * 100) if total_steps > 0 else 0.0
    
    def get_task_experience(self, task_type: str) -> Dict[str, Any]:
        """
        タスクタイプの経験値を取得
        
        Parameters
        ----------
        task_type : str
            タスクタイプ
        
        Returns
        -------
        Dict[str, Any]
            経験値情報
        """
        return self.scores.get(task_type, {
            "total_experience": 0.0,
            "run_count": 0,
            "history": [],
        })
    
    def get_mini_experience(self, mini_name: str, loops: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Mini の経験値を計算
        
        Parameters
        ----------
        mini_name : str
            Mini 名
        loops : List[Dict[str, Any]]
            ループ実行結果のリスト
        
        Returns
        -------
        Dict[str, Any]
            Mini の経験値情報
        """
        mini_steps = []
        for loop in loops:
            steps = loop.get("steps", [])
            for step in steps:
                if step.get("mini", "").lower() == mini_name.lower():
                    mini_steps.append(step)
        
        if not mini_steps:
            return {
                "total_experience": 0.0,
                "step_count": 0,
                "pattern_usage_rate": 0.0,
                "avg_confidence": 0.0,
            }
        
        pattern_applied_count = sum(1 for step in mini_steps if step.get("pattern_applied", False))
        pattern_usage_rate = (pattern_applied_count / len(mini_steps)) * 100 if mini_steps else 0.0
        avg_confidence = sum(step.get("confidence", 0.0) for step in mini_steps) / len(mini_steps) if mini_steps else 0.0
        
        # Mini の経験値 = パターン使用率 × 平均信頼度 × ステップ数
        experience = pattern_usage_rate * avg_confidence * len(mini_steps) / 100
        
        # 経験値マイルストーンをチェック
        milestones = [100, 500, 1000, 2000, 5000]
        achieved_milestones = [m for m in milestones if experience >= m]
        
        # 新しいマイルストーンを記録
        if achieved_milestones:
            try:
                from .pattern_evolution_logger import PatternEvolutionLogger
                evolution_logger = PatternEvolutionLogger()
                
                for milestone in achieved_milestones:
                    # 既に記録済みかチェック（簡易版）
                    # 実際の実装では、既に記録済みのマイルストーンをスキップする必要がある
                    achievement = f"経験値 {milestone} 達成"
                    evolution_logger.log_mini_experience_milestone(
                        mini_name=mini_name,
                        experience_threshold=milestone,
                        achievement=achievement,
                    )
            except ImportError:
                pass
        
        return {
            "total_experience": experience,
            "step_count": len(mini_steps),
            "pattern_usage_rate": pattern_usage_rate,
            "avg_confidence": avg_confidence,
            "achieved_milestones": achieved_milestones,
        }
    
    def get_mini_ranking(self, loops: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Mini ごとの経験値ランキングを取得
        
        Parameters
        ----------
        loops : List[Dict[str, Any]]
            ループ実行結果のリスト
        
        Returns
        -------
        List[Dict[str, Any]]
            Mini ランキング（経験値順）
        """
        mini_scores: Dict[str, float] = {}
        mini_tasks: Dict[str, set] = {}
        mini_step_counts: Dict[str, int] = {}
        mini_pattern_usage: Dict[str, int] = {}
        mini_total_steps: Dict[str, int] = {}
        
        for loop in loops:
            task_type = loop.get("task_type", "unknown")
            steps = loop.get("steps", [])
            
            for step in steps:
                mini = step.get("mini", "unknown")
                if mini == "unknown":
                    continue
                
                # 経験値デルタ（ステップごとの経験値増加）
                experience_delta = step.get("experience_delta", 0.0)
                if experience_delta == 0.0:
                    # 経験値デルタがない場合は、パターン使用と信頼度から推定
                    if step.get("pattern_applied", False):
                        experience_delta = step.get("confidence", 0.0) * 0.1
                    else:
                        experience_delta = step.get("confidence", 0.0) * 0.05
                
                mini_scores[mini] = mini_scores.get(mini, 0.0) + experience_delta
                mini_tasks.setdefault(mini, set()).add(task_type)
                mini_step_counts[mini] = mini_step_counts.get(mini, 0) + 1
                
                if step.get("pattern_applied", False):
                    mini_pattern_usage[mini] = mini_pattern_usage.get(mini, 0) + 1
                mini_total_steps[mini] = mini_total_steps.get(mini, 0) + 1
        
        ranking = []
        for mini, score in mini_scores.items():
            pattern_usage_rate = (mini_pattern_usage.get(mini, 0) / mini_total_steps.get(mini, 1)) * 100 if mini_total_steps.get(mini, 0) > 0 else 0.0
            
            ranking.append({
                "mini": mini,
                "score": score,
                "task_count": len(mini_tasks.get(mini, set())),
                "step_count": mini_step_counts.get(mini, 0),
                "pattern_usage_rate": pattern_usage_rate,
            })
        
        ranking.sort(key=lambda x: x["score"], reverse=True)
        return ranking
    
    def analyze_pattern_lifespan(self, pattern_hash: str, loops: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        パターンの寿命（衰退も含め）を分析
        
        Parameters
        ----------
        pattern_hash : str
            パターンハッシュ
        loops : List[Dict[str, Any]]
            ループ実行結果のリスト
        
        Returns
        -------
        Dict[str, Any]
            パターンの寿命情報
        """
        pattern_usage_history = []
        
        for loop in loops:
            steps = loop.get("steps", [])
            pattern_used = any(
                step.get("pattern_hash") == pattern_hash and step.get("pattern_applied", False)
                for step in steps
            )
            
            if pattern_used:
                pattern_usage_history.append({
                    "timestamp": loop.get("started_at", ""),
                    "success": loop.get("status", loop.get("final_status")) == "done",
                    "step_count": len(steps),
                })
        
        if not pattern_usage_history:
            return {
                "lifespan_days": 0,
                "usage_count": 0,
                "success_rate": 0.0,
                "is_declining": False,
            }
        
        # 最初と最後の使用日時を取得
        timestamps = [h["timestamp"] for h in pattern_usage_history if h["timestamp"]]
        if len(timestamps) >= 2:
            try:
                first_use = datetime.fromisoformat(timestamps[0].replace("Z", "+00:00"))
                last_use = datetime.fromisoformat(timestamps[-1].replace("Z", "+00:00"))
                lifespan_days = (last_use - first_use).days
            except Exception:
                lifespan_days = 0
        else:
            lifespan_days = 0
        
        # 成功率
        success_count = sum(1 for h in pattern_usage_history if h["success"])
        success_rate = success_count / len(pattern_usage_history) if pattern_usage_history else 0.0
        
        # 衰退判定（最近の使用で成功率が下がっているか）
        recent_history = pattern_usage_history[-5:] if len(pattern_usage_history) >= 5 else pattern_usage_history
        recent_success_rate = sum(1 for h in recent_history if h["success"]) / len(recent_history) if recent_history else 0.0
        is_declining = recent_success_rate < success_rate * 0.8  # 最近の成功率が全体の80%未満
        
        return {
            "lifespan_days": lifespan_days,
            "usage_count": len(pattern_usage_history),
            "success_rate": success_rate,
            "recent_success_rate": recent_success_rate,
            "is_declining": is_declining,
        }

