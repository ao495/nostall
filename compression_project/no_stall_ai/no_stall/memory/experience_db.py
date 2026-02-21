"""
experience_db.py
ExperienceDB - タスク実行ログを長期的に保存するDB

JSONL形式で経験データを保存し、検索・分析を可能にする。
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

logger = logging.getLogger("memory.experience_db")


class ExperienceDB:
    """
    経験データベース
    
    タスク実行ログをJSONL形式で保存し、検索・分析を可能にする。
    """
    
    def __init__(self, db_path: str = "memory/experience_db.jsonl"):
        """
        初期化
        
        Parameters
        ----------
        db_path : str
            DBファイルのパス（JSONL形式）
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # DBファイルが存在しない場合は作成
        if not self.db_path.exists():
            self.db_path.touch()
            logger.info(f"Created new ExperienceDB at {self.db_path}")
        else:
            logger.info(f"Loaded existing ExperienceDB from {self.db_path}")
    
    def append_experience(
        self,
        task_payload: Dict[str, Any],
        mini_results: List[Dict[str, Any]],
        winner_id: str,
        judge_summary: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        経験データを追加
        
        Parameters
        ----------
        task_payload : Dict[str, Any]
            タスク情報（text, operation, skill_tag など）
        mini_results : List[Dict[str, Any]]
            各Miniの結果（score, judge_score, latency など）
        winner_id : str
            勝者のMini ID
        judge_summary : Dict[str, Any], optional
            Judgeのサマリー情報
        """
        entry = {
            "timestamp": datetime.now().isoformat(),
            "task_payload": task_payload,
            "mini_results": mini_results,
            "winner_id": winner_id,
            "judge_summary": judge_summary,
        }
        
        try:
            with open(self.db_path, "a", encoding="utf-8") as f:
                json.dump(entry, f, ensure_ascii=False)
                f.write("\n")
            logger.debug(f"Appended experience entry: winner={winner_id}")
        except Exception as e:
            logger.error(f"Failed to append experience: {e}")
    
    def load_recent(self, n: int = 50) -> List[Dict[str, Any]]:
        """
        最近の経験データを読み込む
        
        Parameters
        ----------
        n : int
            読み込む件数
        
        Returns
        -------
        List[Dict[str, Any]]
            経験データのリスト（新しい順）
        """
        try:
            if not self.db_path.exists():
                return []
            
            entries = []
            with open(self.db_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        entry = json.loads(line)
                        entries.append(entry)
                    except json.JSONDecodeError as e:
                        logger.warning(f"Failed to parse line: {e}")
                        continue
            
            # 新しい順にソート（timestampで）
            entries.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
            
            # 最新n件を返す
            return entries[:n]
        except Exception as e:
            logger.error(f"Failed to load recent experiences: {e}")
            return []
    
    def load_by_skill_tag(self, skill_tag: str, limit: int = 50) -> List[Dict[str, Any]]:
        """
        特定のskill_tagでフィルタリングして読み込む
        
        Parameters
        ----------
        skill_tag : str
            スキルタグ
        limit : int
            最大件数
        
        Returns
        -------
        List[Dict[str, Any]]
            フィルタリングされた経験データのリスト
        """
        try:
            if not self.db_path.exists():
                return []
            
            entries = []
            with open(self.db_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        entry = json.loads(line)
                        task_payload = entry.get("task_payload", {})
                        entry_skill_tag = task_payload.get("skill_tag", "")
                        
                        if entry_skill_tag == skill_tag:
                            entries.append(entry)
                    except json.JSONDecodeError as e:
                        logger.warning(f"Failed to parse line: {e}")
                        continue
            
            # 新しい順にソート
            entries.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
            
            # 最新limit件を返す
            return entries[:limit]
        except Exception as e:
            logger.error(f"Failed to load experiences by skill_tag: {e}")
            return []
    
    def save_snapshot(self, snapshot_path: Optional[str] = None) -> None:
        """
        スナップショットを保存（任意）
        
        Parameters
        ----------
        snapshot_path : str, optional
            スナップショットファイルのパス。Noneの場合は自動生成
        """
        try:
            if snapshot_path is None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                snapshot_path = self.db_path.parent / f"experience_db_snapshot_{timestamp}.jsonl"
            
            snapshot_path = Path(snapshot_path)
            
            # 現在のDBをコピー
            if self.db_path.exists():
                import shutil
                shutil.copy2(self.db_path, snapshot_path)
                logger.info(f"Saved snapshot to {snapshot_path}")
            else:
                logger.warning("No DB file to snapshot")
        except Exception as e:
            logger.error(f"Failed to save snapshot: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """
        DBの統計情報を取得
        
        Returns
        -------
        Dict[str, Any]
            統計情報
        """
        try:
            if not self.db_path.exists():
                return {
                    "total_entries": 0,
                    "file_size_bytes": 0,
                }
            
            entries = []
            with open(self.db_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        entries.append(line)
            
            file_size = self.db_path.stat().st_size
            
            return {
                "total_entries": len(entries),
                "file_size_bytes": file_size,
                "db_path": str(self.db_path),
            }
        except Exception as e:
            logger.error(f"Failed to get stats: {e}")
            return {
                "total_entries": 0,
                "file_size_bytes": 0,
                "error": str(e),
            }














