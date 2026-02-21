"""
memory_manager.py
MemoryManager - 経験データを管理し、Mini選択に補正を加える

ExperienceDBを内部で保持し、Commanderから呼べるMemory APIを提供する。
"""

import logging
from typing import Dict, Any, List, Optional
from .experience_db import ExperienceDB

logger = logging.getLogger("memory.memory_manager")


class MemoryManager:
    """
    メモリマネージャー
    
    経験データを管理し、Mini選択に補正を加える。
    """
    
    def __init__(
        self,
        config: Dict[str, Any],
        logger_instance: Optional[logging.Logger] = None,
    ):
        """
        初期化
        
        Parameters
        ----------
        config : Dict[str, Any]
            設定辞書（memoryセクションを含む）
        logger_instance : logging.Logger, optional
            ロガーインスタンス
        """
        self.config = config.get("memory", {})
        self.logger = logger_instance or logger
        
        # 設定値
        self.enabled = self.config.get("enabled", True)
        self.db_path = self.config.get("db_path", "memory/experience_db.jsonl")
        self.recent_limit = self.config.get("recent_limit", 50)
        self.skill_adjust_factor = self.config.get("skill_adjust_factor", 0.01)
        
        # ExperienceDBを初期化
        if self.enabled:
            self.experience_db = ExperienceDB(db_path=self.db_path)
            self.logger.info(f"MemoryManager initialized: db_path={self.db_path}")
        else:
            self.experience_db = None
            self.logger.info("MemoryManager disabled")
    
    def record_parallel_result(
        self,
        task: Dict[str, Any],
        scored_results: List[Dict[str, Any]],
        winner_id: str,
        skill_tag: Optional[str] = None,
    ) -> None:
        """
        並列実行結果を記録
        
        Parameters
        ----------
        task : Dict[str, Any]
            タスク情報（text, operation など）
        scored_results : List[Dict[str, Any]]
            スコア付き結果のリスト
        winner_id : str
            勝者のMini ID
        skill_tag : str, optional
            スキルタグ
        """
        if not self.enabled or not self.experience_db:
            return
        
        try:
            # task_payloadを構築
            task_payload = {
                "text": task.get("text", ""),
                "operation": task.get("operation", ""),
                "skill_tag": skill_tag or task.get("skill_tag", ""),
            }
            
            # mini_resultsを構築
            mini_results = []
            for result in scored_results:
                mini_result = {
                    "mini_id": result.get("mini_id", ""),
                    "success": result.get("success", False),
                    "base_score": result.get("base_score", 0.0),
                    "judge_score": result.get("judge_score"),
                    "final_score": result.get("final_score", 0.0),
                    "result_length": len(str(result.get("result", ""))),
                }
                mini_results.append(mini_result)
            
            # judge_summaryを構築
            judge_summary = None
            if scored_results and scored_results[0].get("judge_score") is not None:
                judge_summary = {
                    "judge_enabled": True,
                    "judge_scores": {
                        r.get("mini_id"): r.get("judge_score")
                        for r in scored_results
                        if r.get("judge_score") is not None
                    },
                }
            
            # ExperienceDBに記録
            self.experience_db.append_experience(
                task_payload=task_payload,
                mini_results=mini_results,
                winner_id=winner_id,
                judge_summary=judge_summary,
            )
            
            self.logger.debug(f"Recorded parallel result: winner={winner_id}, skill_tag={skill_tag}")
        except Exception as e:
            self.logger.error(f"Failed to record parallel result: {e}")
    
    def get_recent_patterns(self, skill_tag: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        最近のパターンを取得
        
        Parameters
        ----------
        skill_tag : str, optional
            スキルタグでフィルタリング
        
        Returns
        -------
        List[Dict[str, Any]]
            最近の経験データのリスト
        """
        if not self.enabled or not self.experience_db:
            return []
        
        try:
            if skill_tag:
                return self.experience_db.load_by_skill_tag(skill_tag, limit=self.recent_limit)
            else:
                return self.experience_db.load_recent(self.recent_limit)
        except Exception as e:
            self.logger.error(f"Failed to get recent patterns: {e}")
            return []
    
    def compute_skill_adjustment(
        self,
        mini_id: str,
        skill_tag: Optional[str] = None,
    ) -> float:
        """
        Miniのskill補正値を計算
        
        直近の結果から、特定Miniが勝った割合を計算し、
        期待値より高ければ補正値を加算、低ければ減算する。
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        skill_tag : str, optional
            スキルタグ
        
        Returns
        -------
        float
            補正値（-skill_adjust_factor から +skill_adjust_factor の範囲）
        """
        if not self.enabled or not self.experience_db:
            return 0.0
        
        try:
            # 最近のパターンを取得
            recent_patterns = self.get_recent_patterns(skill_tag=skill_tag)
            
            if not recent_patterns:
                return 0.0
            
            # 該当Miniが勝った回数をカウント
            wins = 0
            total = len(recent_patterns)
            
            for pattern in recent_patterns:
                winner_id = pattern.get("winner_id", "")
                if winner_id == mini_id:
                    wins += 1
            
            # 勝率を計算
            win_rate = wins / total if total > 0 else 0.0
            
            # 期待値（均等に選ばれる場合）は 1 / 候補数
            # 簡易版として、候補数の平均を推定（実際には各パターンで異なる）
            # ここでは簡易的に 0.2（5候補の平均）を期待値とする
            expected_rate = 0.2
            
            # 補正値を計算
            if win_rate > expected_rate:
                # 期待値より高い → 補正値を加算
                adjustment = self.skill_adjust_factor
            elif win_rate < expected_rate:
                # 期待値より低い → 補正値を減算
                adjustment = -self.skill_adjust_factor
            else:
                adjustment = 0.0
            
            self.logger.debug(
                f"Skill adjustment for {mini_id} (skill_tag={skill_tag}): "
                f"win_rate={win_rate:.3f}, expected={expected_rate:.3f}, adjustment={adjustment:.4f}"
            )
            
            return adjustment
        except Exception as e:
            self.logger.error(f"Failed to compute skill adjustment: {e}")
            return 0.0
    
    def get_mini_win_stats(
        self,
        mini_id: str,
        skill_tag: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Miniの勝利統計を取得
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        skill_tag : str, optional
            スキルタグ
        
        Returns
        -------
        Dict[str, Any]
            統計情報（wins, total, win_rate）
        """
        if not self.enabled or not self.experience_db:
            return {"wins": 0, "total": 0, "win_rate": 0.0}
        
        try:
            recent_patterns = self.get_recent_patterns(skill_tag=skill_tag)
            
            wins = 0
            total = len(recent_patterns)
            
            for pattern in recent_patterns:
                winner_id = pattern.get("winner_id", "")
                if winner_id == mini_id:
                    wins += 1
            
            win_rate = wins / total if total > 0 else 0.0
            
            return {
                "wins": wins,
                "total": total,
                "win_rate": win_rate,
            }
        except Exception as e:
            self.logger.error(f"Failed to get mini win stats: {e}")
            return {"wins": 0, "total": 0, "win_rate": 0.0}














