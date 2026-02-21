"""
log_rotator.py
Factory Layer ログローテーション・圧縮システム

LoopHeal / Optimizer の JSON ログを自動圧縮＋日別ローテーション
"""
from __future__ import annotations

import logging
import gzip
import shutil
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone, timedelta
import json

logger = logging.getLogger("log_rotator")


class LogRotator:
    """
    Factory Layer ログローテーション・圧縮システム
    
    日別ディレクトリへの移動、古いJSONのgzip圧縮、集約ログ生成を実行
    """
    
    def __init__(
        self,
        base_dir: Path,
        log_dirs: Optional[List[str]] = None,
        days_before_compress: int = 1,
        days_before_delete: Optional[int] = None
    ):
        """
        Parameters
        ----------
        base_dir : Path
            プロジェクトルートディレクトリ
        log_dirs : Optional[List[str]]
            ローテーション対象のログディレクトリ（デフォルト: ["logs/factory_tests", "logs/factory_batch"]）
        days_before_compress : int
            何日経過したログを圧縮するか（デフォルト: 1 = 昨日以前）
        days_before_delete : Optional[int]
            何日経過したログを削除するか（Noneの場合は削除しない）
        """
        self.base_dir = Path(base_dir)
        self.log_dirs = log_dirs or ["logs/factory_tests", "logs/factory_batch"]
        self.days_before_compress = days_before_compress
        self.days_before_delete = days_before_delete
        
        # 圧縮済みファイルの拡張子
        self.compressed_ext = ".gz"
    
    def rotate_logs(self, target_date: Optional[datetime] = None) -> Dict[str, Any]:
        """
        ログローテーションを実行
        
        Parameters
        ----------
        target_date : Optional[datetime]
            処理対象の日付（Noneの場合は昨日）
        
        Returns
        -------
        Dict[str, Any]
            ローテーション結果
        """
        if target_date is None:
            target_date = datetime.now(timezone.utc) - timedelta(days=1)
        
        results = {
            "status": "ok",
            "target_date": target_date.date().isoformat(),
            "compressed_files": [],
            "moved_files": [],
            "deleted_files": [],
            "errors": []
        }
        
        for log_dir_name in self.log_dirs:
            log_dir = self.base_dir / log_dir_name
            if not log_dir.exists():
                continue
            
            try:
                # 日別ディレクトリに移動
                dir_result = self._organize_by_date(log_dir, target_date)
                results["moved_files"].extend(dir_result.get("moved", []))
                
                # 古いログを圧縮
                compress_result = self._compress_old_logs(log_dir, target_date)
                results["compressed_files"].extend(compress_result.get("compressed", []))
                
                # 集約ログを生成
                summary_result = self._generate_summary(log_dir, target_date)
                
            except Exception as e:
                error_msg = f"Failed to rotate logs in {log_dir_name}: {str(e)}"
                logger.error(error_msg, exc_info=True)
                results["errors"].append(error_msg)
        
        # 古いログの削除（設定されている場合）
        if self.days_before_delete:
            delete_result = self._delete_old_logs(target_date)
            results["deleted_files"].extend(delete_result.get("deleted", []))
            results["errors"].extend(delete_result.get("errors", []))
        
        if results["errors"]:
            results["status"] = "partial"
        
        logger.info(
            f"[LogRotator] Rotation completed: "
            f"compressed={len(results['compressed_files'])}, "
            f"moved={len(results['moved_files'])}, "
            f"deleted={len(results['deleted_files'])}"
        )
        
        return results
    
    def _organize_by_date(
        self,
        log_dir: Path,
        target_date: datetime
    ) -> Dict[str, Any]:
        """
        ログファイルを日別ディレクトリに整理
        
        Parameters
        ----------
        log_dir : Path
            ログディレクトリ
        target_date : datetime
            処理対象の日付
        
        Returns
        -------
        Dict[str, Any]
            移動結果
        """
        result = {"moved": []}
        date_str = target_date.date().isoformat()
        date_dir = log_dir / date_str
        date_dir.mkdir(exist_ok=True)
        
        # ルートディレクトリのJSONファイルをスキャン
        for log_file in log_dir.glob("*.json"):
            if log_file.parent == log_dir:  # サブディレクトリは除外
                # ファイル名から日付を抽出（例: loop_heal_2025-12-14_11-02-40.json）
                try:
                    file_date_str = self._extract_date_from_filename(log_file.name)
                    if file_date_str == date_str:
                        # 日付ディレクトリに移動
                        dest_path = date_dir / log_file.name
                        shutil.move(str(log_file), str(dest_path))
                        result["moved"].append(str(dest_path))
                        logger.debug(f"[LogRotator] Moved {log_file.name} to {date_str}/")
                except Exception as e:
                    logger.warning(f"[LogRotator] Failed to extract date from {log_file.name}: {e}")
        
        return result
    
    def _extract_date_from_filename(self, filename: str) -> Optional[str]:
        """
        ファイル名から日付を抽出
        
        Parameters
        ----------
        filename : str
            ファイル名（例: loop_heal_2025-12-14_11-02-40.json）
        
        Returns
        -------
        Optional[str]
            日付文字列（YYYY-MM-DD形式、抽出できない場合はNone）
        """
        # YYYY-MM-DD パターンを検索
        import re
        match = re.search(r'(\d{4}-\d{2}-\d{2})', filename)
        if match:
            return match.group(1)
        return None
    
    def _compress_old_logs(
        self,
        log_dir: Path,
        target_date: datetime
    ) -> Dict[str, Any]:
        """
        古いログファイルをgzip圧縮
        
        Parameters
        ----------
        log_dir : Path
            ログディレクトリ
        target_date : datetime
            基準日（この日以前のログを圧縮）
        
        Returns
        -------
        Dict[str, Any]
            圧縮結果
        """
        result = {"compressed": []}
        cutoff_date = target_date - timedelta(days=self.days_before_compress)
        
        # 日付ディレクトリをスキャン
        for date_dir in log_dir.iterdir():
            if not date_dir.is_dir():
                continue
            
            try:
                dir_date = datetime.strptime(date_dir.name, "%Y-%m-%d").date()
                if dir_date <= cutoff_date.date():
                    # このディレクトリ内のJSONファイルを圧縮
                    for json_file in date_dir.glob("*.json"):
                        if json_file.suffix == ".json" and not json_file.name.endswith(self.compressed_ext):
                            compressed_path = json_file.with_suffix(json_file.suffix + self.compressed_ext)
                            
                            # 圧縮実行
                            with open(json_file, "rb") as f_in:
                                with gzip.open(compressed_path, "wb") as f_out:
                                    shutil.copyfileobj(f_in, f_out)
                            
                            # 元ファイルを削除
                            json_file.unlink()
                            result["compressed"].append(str(compressed_path))
                            logger.debug(f"[LogRotator] Compressed {json_file.name}")
                    
            except ValueError:
                # 日付形式でないディレクトリはスキップ
                continue
            except Exception as e:
                logger.warning(f"[LogRotator] Failed to compress logs in {date_dir.name}: {e}")
        
        return result
    
    def _generate_summary(
        self,
        log_dir: Path,
        target_date: datetime
    ) -> Dict[str, Any]:
        """
        日別集約ログを生成（ダッシュボード用）
        
        Parameters
        ----------
        log_dir : Path
            ログディレクトリ
        target_date : datetime
            対象日
        
        Returns
        -------
        Dict[str, Any]
            集約ログ生成結果
        """
        date_str = target_date.date().isoformat()
        date_dir = log_dir / date_str
        
        if not date_dir.exists():
            return {"status": "skipped", "reason": "no_logs"}
        
        # 集約ログ用ディレクトリ
        summary_dir = log_dir / "summaries"
        summary_dir.mkdir(exist_ok=True)
        summary_file = summary_dir / f"summary_{date_str}.json"
        
        # その日の全ログを集約
        summary_data = {
            "date": date_str,
            "total_files": 0,
            "loop_heal_count": 0,
            "batch_count": 0,
            "total_execution_time_ms": 0.0,
            "total_success_rate": 0.0,
            "total_elo_delta": 0.0,
            "files": []
        }
        
        # JSON ファイルを読み込んで集約
        for json_file in date_dir.glob("*.json"):
            if json_file.name.endswith(self.compressed_ext):
                continue  # 圧縮済みはスキップ（必要なら解凍して読む）
            
            try:
                with open(json_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                
                summary_data["total_files"] += 1
                
                # ファイルタイプ判定
                if "loop_id" in data or "pdca_results" in data:
                    summary_data["loop_heal_count"] += 1
                elif "batch_id" in data:
                    summary_data["batch_count"] += 1
                
                # メトリクス集約
                if "execution_time_ms" in data:
                    summary_data["total_execution_time_ms"] += data["execution_time_ms"]
                
                if "success_rate" in data:
                    summary_data["total_success_rate"] += data["success_rate"]
                
                if "elo_delta" in data:
                    summary_data["total_elo_delta"] += data["elo_delta"]
                
                # ファイル情報を保存
                summary_data["files"].append({
                    "filename": json_file.name,
                    "type": "loop_heal" if "loop_id" in data else "batch",
                    "execution_time_ms": data.get("execution_time_ms", 0)
                })
                
            except Exception as e:
                logger.warning(f"[LogRotator] Failed to read {json_file.name}: {e}")
        
        # 集約ログを保存
        try:
            with open(summary_file, "w", encoding="utf-8") as f:
                json.dump(summary_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"[LogRotator] Summary generated: {summary_file}")
            return {"status": "ok", "summary_file": str(summary_file)}
        except Exception as e:
            logger.error(f"[LogRotator] Failed to save summary: {e}")
            return {"status": "error", "error": str(e)}
    
    def _delete_old_logs(
        self,
        target_date: datetime
    ) -> Dict[str, Any]:
        """
        古いログを削除
        
        Parameters
        ----------
        target_date : datetime
            基準日
        
        Returns
        -------
        Dict[str, Any]
            削除結果
        """
        result = {"deleted": [], "errors": []}
        cutoff_date = target_date - timedelta(days=self.days_before_delete)
        
        for log_dir_name in self.log_dirs:
            log_dir = self.base_dir / log_dir_name
            if not log_dir.exists():
                continue
            
            # 日付ディレクトリをスキャン
            for date_dir in log_dir.iterdir():
                if not date_dir.is_dir():
                    continue
                
                try:
                    dir_date = datetime.strptime(date_dir.name, "%Y-%m-%d").date()
                    if dir_date <= cutoff_date.date():
                        # ディレクトリごと削除
                        shutil.rmtree(date_dir)
                        result["deleted"].append(str(date_dir))
                        logger.info(f"[LogRotator] Deleted old log directory: {date_dir.name}")
                except ValueError:
                    continue
                except Exception as e:
                    error_msg = f"Failed to delete {date_dir.name}: {str(e)}"
                    logger.error(error_msg)
                    result["errors"].append(error_msg)
        
        return result
    
    def get_log_statistics(self) -> Dict[str, Any]:
        """
        ログ統計情報を取得
        
        Returns
        -------
        Dict[str, Any]
            ログ統計
        """
        stats = {
            "total_directories": 0,
            "total_files": 0,
            "compressed_files": 0,
            "total_size_bytes": 0,
            "compressed_size_bytes": 0,
            "by_directory": {}
        }
        
        for log_dir_name in self.log_dirs:
            log_dir = self.base_dir / log_dir_name
            if not log_dir.exists():
                continue
            
            dir_stats = {
                "date_dirs": 0,
                "files": 0,
                "compressed": 0,
                "size_bytes": 0
            }
            
            # 日付ディレクトリをスキャン
            for date_dir in log_dir.iterdir():
                if not date_dir.is_dir():
                    continue
                
                dir_stats["date_dirs"] += 1
                
                # ファイルをカウント
                for file_path in date_dir.rglob("*"):
                    if file_path.is_file():
                        dir_stats["files"] += 1
                        file_size = file_path.stat().st_size
                        dir_stats["size_bytes"] += file_size
                        
                        if file_path.suffix == ".gz":
                            dir_stats["compressed"] += 1
                            stats["compressed_size_bytes"] += file_size
                        else:
                            stats["total_size_bytes"] += file_size
            
            stats["by_directory"][log_dir_name] = dir_stats
            stats["total_directories"] += dir_stats["date_dirs"]
            stats["total_files"] += dir_stats["files"]
            stats["compressed_files"] += dir_stats["compressed"]
        
        return stats


