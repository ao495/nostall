"""
pattern_evolution_logger.py
Pattern Evolution Logger - パターン進化ログ

パターンがどう生まれたかを時系列で記録
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from collections import defaultdict
import logging

logger = logging.getLogger("pattern_evolution_logger")


class PatternEvolutionLogger:
    """
    パターン進化ログクラス
    
    パターンの誕生、成長、転移、衰退を時系列で記録
    """
    
    def __init__(self, log_dir: str = "loop_logs", evolution_file: str = "pattern_evolution.jsonl"):
        """
        Parameters
        ----------
        log_dir : str
            ログディレクトリ
        evolution_file : str
            進化ログファイル名
        """
        self.log_dir = Path(log_dir)
        self.evolution_file = self.log_dir / evolution_file
        self.log_dir.mkdir(parents=True, exist_ok=True)
    
    def log_pattern_birth(
        self,
        pattern_hash: str,
        step_sequence: List[str],
        task_type: str,
        initial_success_rate: float,
    ) -> None:
        """
        パターンの誕生を記録
        
        Parameters
        ----------
        pattern_hash : str
            パターンハッシュ
        step_sequence : List[str]
            ステップシーケンス
        task_type : str
            タスクタイプ
        initial_success_rate : float
            初期成功率
        """
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": "pattern_birth",
            "pattern_hash": pattern_hash,
            "step_sequence": step_sequence,
            "task_type": task_type,
            "initial_success_rate": initial_success_rate,
        }
        self._append_log(event)
        logger.info(f"[PatternEvolution] Pattern born: {pattern_hash} for {task_type}")
    
    def log_pattern_growth(
        self,
        pattern_hash: str,
        success_rate_delta: float,
        execution_count: int,
    ) -> None:
        """
        パターンの成長を記録
        
        Parameters
        ----------
        pattern_hash : str
            パターンハッシュ
        success_rate_delta : float
            成功率の変化
        execution_count : int
            実行回数
        """
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": "pattern_growth",
            "pattern_hash": pattern_hash,
            "success_rate_delta": success_rate_delta,
            "execution_count": execution_count,
        }
        self._append_log(event)
        logger.info(f"[PatternEvolution] Pattern growth: {pattern_hash} (+{success_rate_delta:.2%})")
    
    def log_pattern_abstraction(
        self,
        pattern_hash: str,
        abstracted_sequence: List[str],
        abstraction_level: int,
    ) -> None:
        """
        パターンの抽象化を記録
        
        Parameters
        ----------
        pattern_hash : str
            パターンハッシュ
        abstracted_sequence : List[str]
            抽象化されたシーケンス
        abstraction_level : int
            抽象化レベル（1-5）
        """
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": "pattern_abstraction",
            "pattern_hash": pattern_hash,
            "abstracted_sequence": abstracted_sequence,
            "abstraction_level": abstraction_level,
        }
        self._append_log(event)
        logger.info(f"[PatternEvolution] Pattern abstracted: {pattern_hash} (level {abstraction_level})")
    
    def log_pattern_transfer(
        self,
        source_pattern_hash: str,
        target_task_type: str,
        transfer_score: float,
        success: bool,
    ) -> None:
        """
        パターンの転移を記録
        
        Parameters
        ----------
        source_pattern_hash : str
            転移元パターンハッシュ
        target_task_type : str
            転移先タスクタイプ
        transfer_score : float
            転移スコア
        success : bool
            転移成功かどうか
        """
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": "pattern_transfer",
            "source_pattern_hash": source_pattern_hash,
            "target_task_type": target_task_type,
            "transfer_score": transfer_score,
            "success": success,
        }
        self._append_log(event)
        logger.info(f"[PatternEvolution] Pattern transfer: {source_pattern_hash} → {target_task_type} ({'success' if success else 'failed'})")
    
    def log_pattern_decay(
        self,
        pattern_hash: str,
        decay_reason: str,
        final_success_rate: float,
    ) -> None:
        """
        パターンの衰退を記録
        
        Parameters
        ----------
        pattern_hash : str
            パターンハッシュ
        decay_reason : str
            衰退理由（"low_usage", "low_success", "replaced"）
        final_success_rate : float
            最終成功率
        """
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": "pattern_decay",
            "pattern_hash": pattern_hash,
            "decay_reason": decay_reason,
            "final_success_rate": final_success_rate,
        }
        self._append_log(event)
        logger.info(f"[PatternEvolution] Pattern decay: {pattern_hash} (reason: {decay_reason})")
    
    def log_mini_experience_milestone(
        self,
        mini_name: str,
        experience_threshold: float,
        achievement: str,
    ) -> None:
        """
        Mini の経験値マイルストーンを記録
        
        Parameters
        ----------
        mini_name : str
            Mini 名
        experience_threshold : float
            経験値閾値
        achievement : str
            達成内容
        """
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": "mini_milestone",
            "mini_name": mini_name,
            "experience_threshold": experience_threshold,
            "achievement": achievement,
        }
        self._append_log(event)
        logger.info(f"[PatternEvolution] Mini milestone: {mini_name} reached {experience_threshold} XP ({achievement})")
    
    def _append_log(self, event: Dict[str, Any]) -> None:
        """
        ログを追記
        
        Parameters
        ----------
        event : Dict[str, Any]
            イベントデータ
        """
        try:
            with open(self.evolution_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.error(f"[PatternEvolution] Failed to append log: {e}")
    
    def get_evolution_timeline(
        self,
        pattern_hash: Optional[str] = None,
        task_type: Optional[str] = None,
        limit: int = 1000,
    ) -> List[Dict[str, Any]]:
        """
        進化タイムラインを取得
        
        Parameters
        ----------
        pattern_hash : Optional[str]
            パターンハッシュ（フィルタ用）
        task_type : Optional[str]
            タスクタイプ（フィルタ用）
        limit : int
            取得件数の上限
        
        Returns
        -------
        List[Dict[str, Any]]
            進化タイムライン
        """
        if not self.evolution_file.exists():
            return []
        
        timeline = []
        try:
            with open(self.evolution_file, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    event = json.loads(line)
                    
                    # フィルタ
                    if pattern_hash and event.get("pattern_hash") != pattern_hash:
                        continue
                    if task_type and event.get("task_type") != task_type:
                        continue
                    
                    timeline.append(event)
            
            # 時系列でソート
            timeline.sort(key=lambda x: x.get("timestamp", ""))
            
            # 最新の limit 件を返す
            return timeline[-limit:]
        except Exception as e:
            logger.error(f"[PatternEvolution] Failed to read timeline: {e}")
            return []
    
    def get_pattern_lifecycle(self, pattern_hash: str) -> Dict[str, Any]:
        """
        パターンのライフサイクルを取得
        
        Parameters
        ----------
        pattern_hash : str
            パターンハッシュ
        
        Returns
        -------
        Dict[str, Any]
            ライフサイクル情報
        """
        timeline = self.get_evolution_timeline(pattern_hash=pattern_hash)
        
        if not timeline:
            return {
                "pattern_hash": pattern_hash,
                "status": "unknown",
                "events": [],
            }
        
        birth_event = next((e for e in timeline if e.get("event_type") == "pattern_birth"), None)
        decay_event = next((e for e in timeline if e.get("event_type") == "pattern_decay"), None)
        
        return {
            "pattern_hash": pattern_hash,
            "status": "decayed" if decay_event else "active",
            "birth_timestamp": birth_event.get("timestamp") if birth_event else None,
            "decay_timestamp": decay_event.get("timestamp") if decay_event else None,
            "events": timeline,
            "event_count": len(timeline),
        }




