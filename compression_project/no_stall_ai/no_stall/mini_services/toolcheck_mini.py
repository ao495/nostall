"""
toolcheck_mini.py
ToolCheck Mini - ツール検出・診断Mini

開発環境に必要なツールの存在確認、バージョン取得、パス衝突検出を提供します。
"""

import os
import subprocess
import shutil
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from ..mini_base import MiniBase

# Windows用のレジストリ操作
try:
    import winreg
    HAS_WINREG = True
except ImportError:
    HAS_WINREG = False


class ToolCheckMini(MiniBase):
    """
    ツール検出・診断Mini
    
    開発環境に必要なツールの存在確認、バージョン取得、パス衝突検出を提供します。
    """
    
    # 検出対象ツールの定義
    TOOL_DEFINITIONS = {
        "python": {
            "executable": "python.exe",
            "version_flag": "--version",
            "alt_names": ["py", "python3"],
            "check_paths": [
                r"C:\Python*",
                r"C:\Program Files\Python*",
                r"C:\Users\*\AppData\Local\Programs\Python\Python*"
            ]
        },
        "pip": {
            "executable": "pip.exe",
            "version_flag": "--version",
            "alt_names": ["pip3"],
            "check_paths": [
                r"C:\Python*\Scripts",
                r"C:\Users\*\AppData\Local\Programs\Python\Python*\Scripts"
            ]
        },
        "git": {
            "executable": "git.exe",
            "version_flag": "--version",
            "check_paths": [
                r"C:\Program Files\Git\bin",
                r"C:\Program Files (x86)\Git\bin"
            ]
        },
        "node": {
            "executable": "node.exe",
            "version_flag": "--version",
            "check_paths": [
                r"C:\Program Files\nodejs",
                r"C:\Program Files (x86)\nodejs"
            ]
        },
        "npm": {
            "executable": "npm.cmd",
            "version_flag": "--version",
            "check_paths": [
                r"C:\Program Files\nodejs",
                r"C:\Program Files (x86)\nodejs"
            ]
        },
        "ngrok": {
            "executable": "ngrok.exe",
            "version_flag": "version",
            "check_paths": [
                r"C:\Tools\ngrok",
                r"C:\ngrok",
                r"C:\Users\*\AppData\Local\ngrok"
            ]
        },
        "ffmpeg": {
            "executable": "ffmpeg.exe",
            "version_flag": "-version",
            "check_paths": [
                r"C:\ffmpeg",
                r"C:\Program Files\ffmpeg",
                r"C:\Users\*\AppData\Local\Microsoft\WinGet\Packages\*\ffmpeg*\bin"
            ]
        },
        "7zip": {
            "executable": "7z.exe",
            "version_flag": "",
            "check_paths": [
                r"C:\Program Files\7-Zip",
                r"C:\Program Files (x86)\7-Zip"
            ]
        },
        "powershell": {
            "executable": "pwsh.exe",
            "version_flag": "-Version",
            "alt_names": ["powershell"],
            "check_paths": [
                r"C:\Program Files\PowerShell\*"
            ]
        },
        "code": {
            "executable": "code.exe",
            "version_flag": "--version",
            "check_paths": [
                r"C:\Users\*\AppData\Local\Programs\Microsoft VS Code\bin",
                r"C:\Program Files\Microsoft VS Code\bin"
            ]
        },
        "cursor": {
            "executable": "cursor.exe",
            "version_flag": "--version",
            "check_paths": [
                r"C:\Program Files\cursor\resources\app\bin",
                r"C:\Users\*\AppData\Local\Programs\cursor\bin"
            ]
        }
    }
    
    def __init__(self, mini_id: str = None, heartbeat_interval: int = 5, hub_api_url: str = None, skill: str = None):
        """
        ToolCheckMiniの初期化
        
        Parameters
        ----------
        mini_id : str, optional
            既存のmini_idを指定。Noneの場合は自動生成
        heartbeat_interval : int
            心拍送信間隔（秒）
        hub_api_url : str, optional
            Hub APIのURL。Noneの場合はデフォルト値を使用
        skill : str, optional
            Miniのスキル（得意分野）。デフォルトは"toolcheck"
        """
        super().__init__(
            mini_id=mini_id or "toolcheck_mini_001",
            capabilities=["heartbeat", "monitor", "task", "diagnose", "check"],
            heartbeat_interval=heartbeat_interval,
            hub_api_url=hub_api_url,
            skill=skill or "toolcheck"
        )
        self.logger.info(f"ToolCheckMini initialized (skill={self.skill})")
    
    def find_executable(self, tool_name: str) -> List[Path]:
        """
        実行ファイルを検索（PATH環境変数から）
        
        Parameters
        ----------
        tool_name : str
            ツール名（例: "python.exe", "git.exe"）
        
        Returns
        -------
        List[Path]
            見つかった実行ファイルのパスリスト
        """
        found_paths = []
        
        # PATH環境変数から検索
        path_str = os.environ.get("PATH", "")
        paths = path_str.split(os.pathsep) if path_str else []
        
        for path_dir in paths:
            if not path_dir:
                continue
            
            try:
                path_obj = Path(path_dir)
                if path_obj.exists() and path_obj.is_dir():
                    exe_path = path_obj / tool_name
                    if exe_path.exists() and exe_path.is_file():
                        found_paths.append(exe_path.resolve())
            except Exception:
                continue
        
        # shutil.which も使用
        which_path = shutil.which(tool_name)
        if which_path:
            which_path_obj = Path(which_path).resolve()
            if which_path_obj not in found_paths:
                found_paths.append(which_path_obj)
        
        return found_paths
    
    def get_tool_version(self, tool_path: Path, version_flag: str = "--version") -> Optional[str]:
        """
        ツールのバージョンを取得
        
        Parameters
        ----------
        tool_path : Path
            ツールの実行ファイルパス
        version_flag : str
            バージョン取得用のフラグ
        
        Returns
        -------
        Optional[str]
            バージョン文字列、取得失敗時はNone
        """
        if not tool_path.exists():
            return None
        
        try:
            # バージョン取得コマンドを実行
            cmd = [str(tool_path)]
            if version_flag:
                cmd.append(version_flag)
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=5,
                encoding="utf-8",
                errors="ignore"
            )
            
            if result.returncode == 0:
                # バージョン文字列を抽出（最初の行から）
                output = result.stdout.strip()
                if output:
                    # バージョン番号を抽出（例: "Python 3.13.0" -> "3.13.0"）
                    import re
                    version_match = re.search(r'(\d+\.\d+\.\d+)', output)
                    if version_match:
                        return version_match.group(1)
                    # バージョン番号が2桁の場合（例: "3.13"）
                    version_match = re.search(r'(\d+\.\d+)', output)
                    if version_match:
                        return version_match.group(1)
                    # そのまま返す
                    return output.split('\n')[0].strip()
            
            return None
        
        except Exception as e:
            self.logger.debug(f"Failed to get version for {tool_path}: {e}")
            return None
    
    def check_tool(self, tool_name: str) -> Dict[str, Any]:
        """
        ツールの存在確認と情報取得
        
        Parameters
        ----------
        tool_name : str
            ツール名（"python", "git", "node" など）
        
        Returns
        -------
        Dict[str, Any]
            ツール情報
            {
                "tool": str,
                "status": "ok" | "missing" | "conflict",
                "path": Optional[str],
                "version": Optional[str],
                "conflicts": List[str],
                "recommend": Optional[str]
            }
        """
        tool_def = self.TOOL_DEFINITIONS.get(tool_name)
        if not tool_def:
            return {
                "tool": tool_name,
                "status": "unknown",
                "error": f"Unknown tool: {tool_name}"
            }
        
        executable = tool_def.get("executable")
        version_flag = tool_def.get("version_flag", "--version")
        alt_names = tool_def.get("alt_names", [])
        
        # 実行ファイルを検索
        found_paths = self.find_executable(executable)
        
        # 代替名も検索
        for alt_name in alt_names:
            alt_paths = self.find_executable(alt_name)
            for alt_path in alt_paths:
                if alt_path not in found_paths:
                    found_paths.append(alt_path)
        
        if not found_paths:
            # ツールが見つからない
            return {
                "tool": tool_name,
                "status": "missing",
                "path": None,
                "version": None,
                "recommend": self._get_install_recommendation(tool_name)
            }
        
        if len(found_paths) > 1:
            # パス衝突
            primary_path = found_paths[0]
            version = self.get_tool_version(primary_path, version_flag)
            
            return {
                "tool": tool_name,
                "status": "conflict",
                "path": str(primary_path),
                "version": version,
                "conflicts": [str(p) for p in found_paths[1:]],
                "recommend": f"複数のパスで {executable} が見つかりました。最初のパスが使用されます。"
            }
        
        # 正常
        primary_path = found_paths[0]
        version = self.get_tool_version(primary_path, version_flag)
        
        return {
            "tool": tool_name,
            "status": "ok",
            "path": str(primary_path),
            "version": version
        }
    
    def _get_install_recommendation(self, tool_name: str) -> str:
        """
        インストール推奨メッセージを取得
        
        Parameters
        ----------
        tool_name : str
            ツール名
        
        Returns
        -------
        str
            推奨メッセージ
        """
        recommendations = {
            "python": "Winget または Python公式サイトからインストール可能",
            "pip": "Pythonと一緒にインストールされます",
            "git": "Winget または Git公式サイトからインストール可能",
            "node": "Winget または Node.js公式サイトからインストール可能",
            "npm": "Node.jsと一緒にインストールされます",
            "ngrok": "ngrok公式サイトからダウンロード可能",
            "ffmpeg": "Winget からインストール可能",
            "7zip": "Winget または 7-Zip公式サイトからインストール可能",
            "powershell": "Microsoft Store または PowerShell公式サイトからインストール可能",
            "code": "Microsoft Store または VS Code公式サイトからインストール可能",
            "cursor": "Cursor公式サイトからインストール可能"
        }
        
        return recommendations.get(tool_name, "インストール方法を確認してください")
    
    def check_all_tools(self) -> Dict[str, Any]:
        """
        すべてのツールをチェック
        
        Returns
        -------
        Dict[str, Any]
            全ツールのチェック結果
            {
                "timestamp": str,
                "tools": Dict[str, Dict],
                "conflicts": List[Dict],
                "missing": List[str],
                "summary": Dict
            }
        """
        results = {}
        conflicts = []
        missing = []
        
        for tool_name in self.TOOL_DEFINITIONS.keys():
            tool_result = self.check_tool(tool_name)
            results[tool_name] = tool_result
            
            if tool_result.get("status") == "conflict":
                conflicts.append(tool_result)
            elif tool_result.get("status") == "missing":
                missing.append(tool_name)
        
        # サマリー
        total_tools = len(self.TOOL_DEFINITIONS)
        ok_count = sum(1 for r in results.values() if r.get("status") == "ok")
        conflict_count = len(conflicts)
        missing_count = len(missing)
        
        return {
            "timestamp": datetime.now().isoformat(),
            "tools": results,
            "conflicts": conflicts,
            "missing": missing,
            "summary": {
                "total": total_tools,
                "ok": ok_count,
                "conflicts": conflict_count,
                "missing": missing_count
            }
        }
    
    def detect_path_conflicts(self) -> List[Dict[str, Any]]:
        """
        PATH上のパス衝突を検出
        
        同じ名前の実行ファイルが複数のパスに存在する場合を検出します。
        
        Returns
        -------
        List[Dict[str, Any]]
            衝突情報のリスト
            [
                {
                    "executable": str,
                    "paths": List[str],
                    "count": int
                }
            ]
        """
        conflicts = []
        executable_map = {}
        
        # PATH環境変数からすべての実行ファイルを収集
        path_str = os.environ.get("PATH", "")
        paths = path_str.split(os.pathsep) if path_str else []
        
        for path_dir in paths:
            if not path_dir:
                continue
            
            try:
                path_obj = Path(path_dir)
                if path_obj.exists() and path_obj.is_dir():
                    # .exe, .cmd, .bat ファイルを検索
                    for ext in [".exe", ".cmd", ".bat"]:
                        for exe_file in path_obj.glob(f"*{ext}"):
                            exe_name = exe_file.name.lower()
                            if exe_name not in executable_map:
                                executable_map[exe_name] = []
                            exe_path = exe_file.resolve()
                            if exe_path not in executable_map[exe_name]:
                                executable_map[exe_name].append(exe_path)
            except Exception:
                continue
        
        # 衝突を検出（2つ以上のパスに存在する場合）
        for exe_name, exe_paths in executable_map.items():
            if len(exe_paths) > 1:
                conflicts.append({
                    "executable": exe_name,
                    "paths": [str(p) for p in exe_paths],
                    "count": len(exe_paths)
                })
        
        return conflicts
    
    def handle_task_commander(self, task: str, **kwargs) -> Dict[str, Any]:
        """
        Commander形式のタスク処理
        
        Parameters
        ----------
        task : str
            タスク名（"check", "check_all", "conflicts"）
        **kwargs
            追加パラメータ
        
        Returns
        -------
        Dict[str, Any]
            処理結果（Commander形式）
        """
        if task == "check":
            # 特定のツールをチェック
            tool_name = kwargs.get("tool")
            if not tool_name:
                return {
                    "mini": "toolcheck",
                    "task": "check",
                    "status": "error",
                    "error": "tool parameter is required"
                }
            
            result = self.check_tool(tool_name)
            return {
                "mini": "toolcheck",
                "task": "check",
                "status": "ok",
                "result": result
            }
        
        if task == "check_all":
            # すべてのツールをチェック
            result = self.check_all_tools()
            return {
                "mini": "toolcheck",
                "task": "check_all",
                "status": "ok",
                "result": result
            }
        
        if task == "conflicts":
            # パス衝突を検出
            conflicts = self.detect_path_conflicts()
            return {
                "mini": "toolcheck",
                "task": "conflicts",
                "status": "ok",
                "result": {
                    "conflicts": conflicts,
                    "count": len(conflicts)
                }
            }
        
        return {
            "mini": "toolcheck",
            "task": task,
            "status": "unknown_task"
        }


def main():
    """テスト実行"""
    mini = ToolCheckMini()
    
    print("=" * 60)
    print("ToolCheck Mini - ツール検出テスト")
    print("=" * 60)
    print()
    
    # すべてのツールをチェック
    result = mini.check_all_tools()
    
    # サマリー表示
    summary = result["summary"]
    print("📊 チェックサマリー:")
    print(f"  総ツール数: {summary['total']}")
    print(f"  OK: {summary['ok']}")
    print(f"  衝突: {summary['conflicts']}")
    print(f"  見つからない: {summary['missing']}")
    print()
    
    # 見つからないツール
    if result["missing"]:
        print("❌ 見つからないツール:")
        for tool in result["missing"]:
            tool_info = result["tools"][tool]
            print(f"  - {tool}: {tool_info.get('recommend', '')}")
        print()
    
    # 衝突ツール
    if result["conflicts"]:
        print("⚠️  パス衝突:")
        for conflict in result["conflicts"]:
            print(f"  - {conflict['tool']}: {len(conflict.get('conflicts', []))} 個の衝突")
        print()
    
    # 正常なツール（最初の5個）
    ok_tools = [name for name, info in result["tools"].items() if info.get("status") == "ok"]
    if ok_tools:
        print("✅ 正常なツール（最初の5個）:")
        for tool_name in ok_tools[:5]:
            tool_info = result["tools"][tool_name]
            version = tool_info.get("version", "unknown")
            print(f"  - {tool_name}: {version}")
        print()


if __name__ == "__main__":
    main()











