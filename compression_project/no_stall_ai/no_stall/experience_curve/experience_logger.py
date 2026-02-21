"""
experience_logger.py
協力推論の経験ログを記録・管理

B（ZeroTokenRouter協力推論）で生成されたログを、C（ExperienceCurve学習）で利用可能な形式で保存する。
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional
import logging

logger = logging.getLogger("experience_curve")


class ExperienceLogger:
    """協力推論の経験ログを記録"""
    
    def __init__(self, log_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        log_dir : Optional[Path]
            ログディレクトリ（Noneの場合はデフォルト位置）
        """
        if log_dir is None:
            # デフォルト: no_stall_ai/logs/experience_curve/
            base_dir = Path(__file__).resolve().parents[2]  # no_stall_ai
            self.log_dir = base_dir / "logs" / "experience_curve"
        else:
            self.log_dir = Path(log_dir)
        
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.log_file = self.log_dir / "experience_log.jsonl"
    
    def log_integration_attempt(
        self,
        task_summary: str,
        used_minis: List[str],
        integration_strategy: str,
        per_mini_results: List[Dict[str, Any]],
        final_response: Optional[Dict[str, Any]] = None,
        response: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
        task_id: Optional[str] = None,
    ) -> str:
        """
        協力推論の試行をログに記録
        
        Parameters
        ----------
        task_summary : str
            タスクの要約
        used_minis : List[str]
            使用したMini名のリスト
        integration_strategy : str
            使用した統合戦略
        per_mini_results : List[Dict[str, Any]]
            各Miniの結果
            [
                {
                    "name": "ClarifyMini",
                    "confidence": 0.82,
                    "latency_ms": 850,
                    "selected": True,  # 統合結果に採用されたか
                    "response": {...}  # 元のレスポンス（オプション）
                },
                ...
            ]
        final_response : Optional[Dict[str, Any]]
            最終的な統合レスポンス
        error : Optional[str]
            エラーメッセージ（エラー時）
        task_id : Optional[str]
            タスクID（指定されない場合は生成）
        
        Returns
        -------
        str
            生成されたタスクID
        """
        if task_id is None:
            task_id = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:8]}"
        
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "task_id": task_id,
            "task_summary": task_summary,
            "used_minis": used_minis,
            "integration_strategy": integration_strategy,
            "per_mini": per_mini_results,
            "final_response": final_response,
            "response": response,
            "final_decision_quality": None,  # 後から埋める: 成功 / 失敗 / 人間評価
            "error": error,
        }
        
        # JSONL形式で追記
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
            
            logger.debug(f"[ExperienceLogger] Logged task: {task_id}")
            return task_id
        except Exception as e:
            logger.error(f"[ExperienceLogger] Failed to log entry: {e}")
            return task_id
    
    def update_decision_quality(
        self,
        task_id: str,
        quality: str,
        score: Optional[float] = None,
        notes: Optional[str] = None,
    ) -> bool:
        """
        既存のログエントリの決定品質を更新
        
        Parameters
        ----------
        task_id : str
            タスクID
        quality : str
            品質評価 ("success", "failure", "partial", "human_rated:good", など)
        score : Optional[float]
            スコア（0.0-1.0）
        notes : Optional[str]
            メモ
        
        Returns
        -------
        bool
            更新成功時True
        """
        try:
            # 全ログを読み込み、該当エントリを更新
            entries = []
            found = False
            
            if not self.log_file.exists():
                logger.warning(f"[ExperienceLogger] Log file not found: {self.log_file}")
                return False
            
            with open(self.log_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        entry = json.loads(line)
                        if entry.get("task_id") == task_id:
                            entry["final_decision_quality"] = quality
                            if score is not None:
                                entry["quality_score"] = score
                            if notes:
                                entry["quality_notes"] = notes
                            found = True
                        entries.append(entry)
            
            if not found:
                logger.warning(f"[ExperienceLogger] Task ID not found: {task_id}")
                return False
            
            # 書き戻し
            with open(self.log_file, "w", encoding="utf-8") as f:
                for entry in entries:
                    f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            
            logger.info(f"[ExperienceLogger] Updated decision quality for {task_id}: {quality}")
            return True
            
        except Exception as e:
            logger.error(f"[ExperienceLogger] Failed to update decision quality: {e}")
            return False
    
    def load_recent_logs(
        self,
        limit: int = 1000,
        task_type: Optional[str] = None,
        integration_strategy: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        最近のログを読み込み
        
        Parameters
        ----------
        limit : int
            読み込む最大件数
        task_type : Optional[str]
            タスクタイプでフィルタ（task_summaryに含まれるかチェック）
        integration_strategy : Optional[str]
            統合戦略でフィルタ
        
        Returns
        -------
        List[Dict[str, Any]]
            ログエントリのリスト
        """
        if not self.log_file.exists():
            return []
        
        entries = []
        try:
            with open(self.log_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        entry = json.loads(line)
                        
                        # フィルタリング
                        if task_type and task_type.lower() not in entry.get("task_summary", "").lower():
                            continue
                        if integration_strategy and entry.get("integration_strategy") != integration_strategy:
                            continue
                        
                        entries.append(entry)
            
            # 最新のlimit件を返す
            return entries[-limit:] if len(entries) > limit else entries
            
        except Exception as e:
            logger.error(f"[ExperienceLogger] Failed to load logs: {e}")
            return []

