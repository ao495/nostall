"""
recovery_actions.py
自動復旧アクション - 問題検出時の自動復旧処理
"""
import asyncio
import httpx
import subprocess
import sys
from pathlib import Path
from typing import Dict, Any, List, Optional


class RecoveryActions:
    """自動復旧アクション"""
    
    def __init__(self, hub_url: str = "http://127.0.0.1:8100"):
        self.hub_url = hub_url
        self.timeout = 30.0
        self.base_dir = Path(__file__).resolve().parents[4]  # compression_project
    
    async def auto_recover(self, test_result: Dict[str, Any]) -> Dict[str, Any]:
        """
        テスト結果に基づいて自動復旧を実行
        
        Parameters
        ----------
        test_result : Dict[str, Any]
            テスト結果
            
        Returns
        -------
        Dict[str, Any]
            復旧結果
        """
        recovery_result = {
            "actions_taken": [],
            "success": True,
            "errors": []
        }
        
        # Clarify Mini不足の復旧
        clarify_status = test_result.get("clarify", {})
        if clarify_status.get("ok", 0) == 0:
            try:
                await self.fix_missing_clarify(depth=0)
                recovery_result["actions_taken"].append("spawned_clarify_depth0")
            except Exception as e:
                recovery_result["errors"].append(f"Failed to spawn clarify depth0: {e}")
                recovery_result["success"] = False
        
        # Commit Mini不足の復旧
        commit_status = test_result.get("commit", {})
        if commit_status.get("ok", 0) == 0:
            try:
                await self.fix_missing_commit()
                recovery_result["actions_taken"].append("spawned_commit")
            except Exception as e:
                recovery_result["errors"].append(f"Failed to spawn commit: {e}")
                recovery_result["success"] = False
        
        # Hub不応答の復旧
        if test_result.get("hub") == "fail":
            try:
                await self.restart_hub()
                recovery_result["actions_taken"].append("restarted_hub")
            except Exception as e:
                recovery_result["errors"].append(f"Failed to restart hub: {e}")
                recovery_result["success"] = False
        
        # Commander不応答の復旧
        if test_result.get("commander") == "fail":
            try:
                await self.restart_commander()
                recovery_result["actions_taken"].append("restarted_commander")
            except Exception as e:
                recovery_result["errors"].append(f"Failed to restart commander: {e}")
                recovery_result["success"] = False
        
        return recovery_result
    
    async def fix_missing_clarify(self, depth: int = 0) -> bool:
        """
        Clarify Mini不足を修正
        
        Parameters
        ----------
        depth : int
            深度（0, 1, 3）
            
        Returns
        -------
        bool
            成功したかどうか
        """
        try:
            # mini_managerのmutateコマンドを使用
            cmd = [
                sys.executable,
                "-m", "no_stall_ai.no_stall.mini_manager",
                "mutate",
                "--count", "1",
                "--depth", str(depth)
            ]
            result = subprocess.run(
                cmd,
                cwd=str(self.base_dir),
                capture_output=True,
                text=True,
                timeout=30
            )
            return result.returncode == 0
        except Exception as e:
            print(f"[Recovery] Failed to spawn clarify depth{depth}: {e}")
            return False
    
    async def fix_missing_commit(self) -> bool:
        """
        Commit Mini不足を修正
        
        Returns
        -------
        bool
            成功したかどうか
        """
        try:
            # mini_managerのstartコマンドを使用（既存のcommit miniを起動）
            cmd = [
                sys.executable,
                "-m", "no_stall_ai.no_stall.mini_manager",
                "start"
            ]
            result = subprocess.run(
                cmd,
                cwd=str(self.base_dir),
                capture_output=True,
                text=True,
                timeout=30
            )
            return result.returncode == 0
        except Exception as e:
            print(f"[Recovery] Failed to spawn commit: {e}")
            return False
    
    async def restart_mini(self, mini_id: str) -> bool:
        """
        Miniを再起動
        
        Parameters
        ----------
        mini_id : str
            Mini ID
            
        Returns
        -------
        bool
            成功したかどうか
        """
        try:
            # mini_managerのrestartコマンドを使用
            cmd = [
                sys.executable,
                "-m", "no_stall_ai.no_stall.mini_manager",
                "restart",
                mini_id
            ]
            result = subprocess.run(
                cmd,
                cwd=str(self.base_dir),
                capture_output=True,
                text=True,
                timeout=30
            )
            return result.returncode == 0
        except Exception as e:
            print(f"[Recovery] Failed to restart mini {mini_id}: {e}")
            return False
    
    async def restart_hub(self) -> bool:
        """
        Hubを再起動
        
        Returns
        -------
        bool
            成功したかどうか
        """
        try:
            # Hubプロセスを探して再起動
            # 実際の実装では、プロセス管理を使用
            print("[Recovery] Hub restart requested (manual intervention may be required)")
            return False  # 自動再起動は危険なため、警告のみ
        except Exception as e:
            print(f"[Recovery] Failed to restart hub: {e}")
            return False
    
    async def restart_commander(self) -> bool:
        """
        Commanderを再起動
        
        Returns
        -------
        bool
            成功したかどうか
        """
        try:
            # Commanderプロセスを探して再起動
            # 実際の実装では、プロセス管理を使用
            print("[Recovery] Commander restart requested (manual intervention may be required)")
            return False  # 自動再起動は危険なため、警告のみ
        except Exception as e:
            print(f"[Recovery] Failed to restart commander: {e}")
            return False














