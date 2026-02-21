"""
autofix_mini.py
AutoFix Mini - ツール競合自動解消Mini

ToolCheck Mini の結果から競合ツールを取得し、正とするパスを1つ選んで
それ以外を PATH から取り除く案を生成し、EnvFix Mini に PATH 書き換えを任せます。
"""

import os
from typing import Dict, List, Any, Optional
from datetime import datetime
from ..mini_base import MiniBase


class AutoFixMini(MiniBase):
    """
    ツール競合を自動で解消する Mini
    
    - ToolCheckMini の結果から競合ツールを取得
    - 正とするパスを1つ選び、それ以外を PATH から取り除く案を生成
    - EnvFixMini に PATH 書き換えを任せる
    """
    
    def __init__(self, mini_id: str = None, heartbeat_interval: int = 5, hub_api_url: str = None, skill: str = None):
        """
        AutoFixMiniの初期化
        
        Parameters
        ----------
        mini_id : str, optional
            既存のmini_idを指定。Noneの場合は自動生成
        heartbeat_interval : int
            心拍送信間隔（秒）
        hub_api_url : str, optional
            Hub APIのURL。Noneの場合はデフォルト値を使用
        skill : str, optional
            Miniのスキル（得意分野）。デフォルトは"autofix"
        """
        super().__init__(
            mini_id=mini_id or "autofix_mini_001",
            capabilities=["heartbeat", "monitor", "task", "diagnose", "fix"],
            heartbeat_interval=heartbeat_interval,
            hub_api_url=hub_api_url,
            skill=skill or "autofix"
        )
        self.logger.info(f"AutoFixMini initialized (skill={self.skill})")
        
        # EnvFixMini と ToolCheckMini のインスタンスを作成
        try:
            from .envfix_mini import EnvFixMini
            from .toolcheck_mini import ToolCheckMini
            self.envfix = EnvFixMini()
            self.toolcheck = ToolCheckMini()
        except Exception as e:
            self.logger.error(f"Failed to initialize EnvFixMini or ToolCheckMini: {e}")
            self.envfix = None
            self.toolcheck = None
    
    def _get_tool_status(self) -> Dict[str, Any]:
        """
        ToolCheckMiniから最新のツール状態を取得
        
        Returns
        -------
        Dict[str, Any]
            ツール状態（conflicts を含む）
        """
        if not self.toolcheck:
            return {}
        
        try:
            result = self.toolcheck.check_all_tools()
            return result
        except Exception as e:
            self.logger.error(f"Failed to get tool status: {e}")
            return {}
    
    def _select_preferred_dir(self, tool: str, dirs: List[str]) -> str:
        """
        競合しているディレクトリ群の中から「正」とするディレクトリを1つ選ぶ。
        標準ルール（safe）でスコアリングする。
        
        Parameters
        ----------
        tool : str
            ツール名
        dirs : List[str]
            競合しているディレクトリのリスト
        
        Returns
        -------
        str
            優先されるディレクトリパス
        """
        tool = (tool or "").lower()
        
        def score(path: str) -> int:
            s = path.lower()
            sc = 0
            
            # 共通優先ルール
            if "program files" in s:
                sc += 100
            if "windowsapps" in s:
                sc -= 50  # Store版などは優先度を下げる
            if "appdata" in s:
                sc += 5
            
            # ツール別調整
            if tool == "python":
                if "python3" in s or "python31" in s:
                    sc += 30
                if "python" in s and "scripts" not in s:
                    sc += 10
            if tool in ("node", "npm"):
                if "nodejs" in s:
                    sc += 30
            if tool == "git":
                if "git" in s and "cmd" in s:
                    sc += 20
            if tool == "ffmpeg":
                if "ffmpeg" in s and "bin" in s:
                    sc += 20
            if tool in ("pwsh", "powershell"):
                if "powershell" in s and "7" in s:
                    sc += 30
            
            return sc
        
        if not dirs:
            return ""
        
        return sorted(dirs, key=score, reverse=True)[0]
    
    def diagnose_conflicts(self) -> Dict[str, Any]:
        """
        ToolCheckMiniの結果から競合情報を抽出して返すだけ（修復はしない）
        
        Returns
        -------
        Dict[str, Any]
            競合診断結果
        """
        status = self._get_tool_status()
        conflicts = status.get("conflicts", [])
        
        return {
            "mini": "autofix",
            "task": "diagnose_conflicts",
            "status": "ok",
            "conflicts": conflicts,
            "count": len(conflicts)
        }
    
    def build_fix_plan(self, mode: str = "safe") -> Dict[str, Any]:
        """
        競合情報から PATH 修正案を作る（まだ適用しない）
        
        Parameters
        ----------
        mode : str
            モード（"safe": 安全モード, "aggressive": 攻めモード）
        
        Returns
        -------
        Dict[str, Any]
            修正案
        """
        if not self.envfix:
            return {
                "error": "EnvFixMini is not available"
            }
        
        status = self._get_tool_status()
        conflicts = status.get("conflicts", [])
        
        # 現在の PATH をリスト化
        raw_path = os.environ.get("PATH", "")
        path_list = self.envfix.split_path_list(raw_path)
        
        # ツールごとに「残すディレクトリ」と「削除候補ディレクトリ」を決める
        keep_dirs = set()
        remove_dirs = set()
        
        conflict_details = []
        
        for c in conflicts:
            # 想定フォーマット: {"tool": "python", "paths": ["C:\\...\\python.exe", ...]}
            tool = c.get("tool")
            exe_paths = c.get("conflicts", [])  # ToolCheckMiniの形式に合わせる
            
            # 元のパスも含める
            primary_path = c.get("path")
            if primary_path:
                exe_paths = [primary_path] + exe_paths
            
            if not exe_paths:
                continue
            
            # exe のあるディレクトリに変換
            dirs = list({os.path.dirname(p) for p in exe_paths if p})
            
            if not dirs:
                continue
            
            preferred_dir = self._select_preferred_dir(tool, dirs)
            keep_dirs.add(preferred_dir)
            
            removed_for_tool = []
            for d in dirs:
                if d != preferred_dir:
                    remove_dirs.add(d)
                    removed_for_tool.append(d)
            
            conflict_details.append({
                "tool": tool,
                "preferred": preferred_dir,
                "removed": removed_for_tool
            })
        
        cleaned_list: List[str] = []
        removed_effective: List[str] = []
        
        for p in path_list:
            if p in remove_dirs:
                removed_effective.append(p)
                continue
            cleaned_list.append(p)
        
        new_path = ";".join(cleaned_list) if os.name == "nt" else ":".join(cleaned_list)
        
        plan: Dict[str, Any] = {
            "mode": mode,
            "original_count": len(path_list),
            "cleaned_count": len(cleaned_list),
            "removed_conflict_dirs": removed_effective,
            "kept_dirs": list(keep_dirs),
            "conflict_details": conflict_details,
            "new_path": new_path,
            "timestamp": datetime.now().isoformat()
        }
        
        return plan
    
    def apply_fix(self, mode: str = "safe", dry_run: bool = True) -> Dict[str, Any]:
        """
        実際に PATH を修正する
        
        Parameters
        ----------
        mode : str
            モード（"safe": 安全モード, "aggressive": 攻めモード）
        dry_run : bool
            Trueの場合、変更案だけ返す
        
        Returns
        -------
        Dict[str, Any]
            適用結果
        """
        if not self.envfix:
            return {
                "mini": "autofix",
                "task": "apply",
                "status": "error",
                "error": "EnvFixMini is not available"
            }
        
        plan = self.build_fix_plan(mode=mode)
        
        if "error" in plan:
            return {
                "mini": "autofix",
                "task": "apply",
                "status": "error",
                "error": plan["error"]
            }
        
        # 念のためバックアップ
        backup_path = None
        try:
            backup_path = self.envfix.backup_path()
        except Exception as e:
            self.logger.warning(f"Failed to create backup: {e}")
        
        if dry_run:
            return {
                "mini": "autofix",
                "task": "apply",
                "status": "dry_run",
                "backup": str(backup_path) if backup_path else None,
                "plan": plan,
            }
        
        # EnvFixMini に適用してもらう
        try:
            apply_result = self.envfix.apply_patch(plan=plan, dry_run=False, create_backup=True)
            
            return {
                "mini": "autofix",
                "task": "apply",
                "status": "applied" if apply_result.get("success") else "error",
                "backup": str(backup_path) if backup_path else apply_result.get("backup_path"),
                "plan": plan,
                "apply_result": apply_result
            }
        except Exception as e:
            return {
                "mini": "autofix",
                "task": "apply",
                "status": "error",
                "error": str(e),
                "backup": str(backup_path) if backup_path else None,
                "plan": plan
            }
    
    def handle_task_commander(self, task: str, **kwargs) -> Dict[str, Any]:
        """
        Commander形式のタスク処理
        
        Parameters
        ----------
        task : str
            タスク名（"diagnose", "plan", "apply", "fix"）
        **kwargs
            追加パラメータ（mode, dry_run など）
        
        Returns
        -------
        Dict[str, Any]
            処理結果（Commander形式）
        """
        mode = kwargs.get("mode", "safe")
        dry_run = kwargs.get("dry_run", True)
        
        if task in ("diagnose", "diagnose_conflicts"):
            result = self.diagnose_conflicts()
            return {
                "mini": "autofix",
                "task": "diagnose",
                "status": "ok",
                "result": result
            }
        
        if task in ("plan", "plan_conflicts"):
            plan = self.build_fix_plan(mode=mode)
            return {
                "mini": "autofix",
                "task": f"plan({mode})",
                "status": "ok",
                "result": plan,
            }
        
        if task in ("apply", "fix", "autofix"):
            result = self.apply_fix(mode=mode, dry_run=dry_run)
            return {
                "mini": "autofix",
                "task": f"apply({mode}, dry_run={dry_run})",
                "status": result.get("status", "ok"),
                "result": result,
            }
        
        return {
            "mini": "autofix",
            "task": task,
            "status": "unknown_task"
        }


def main():
    """テスト実行"""
    mini = AutoFixMini()
    
    print("=" * 60)
    print("AutoFix Mini - 競合解消テスト")
    print("=" * 60)
    print()
    
    # 競合診断
    print("[テスト1] 競合診断")
    diagnose_result = mini.diagnose_conflicts()
    print(f"競合数: {diagnose_result.get('count', 0)}")
    print()
    
    # 修正案生成
    print("[テスト2] 修正案生成")
    plan = mini.build_fix_plan(mode="safe")
    print(f"元のパス数: {plan.get('original_count', 0)}")
    print(f"修復後のパス数: {plan.get('cleaned_count', 0)}")
    print(f"削除される競合ディレクトリ数: {len(plan.get('removed_conflict_dirs', []))}")
    print()


if __name__ == "__main__":
    main()











