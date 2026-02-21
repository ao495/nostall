"""
installguide_mini.py
InstallGuide Mini - インストール誘導Mini

ToolCheck Mini の結果に基づき、必要なツールのインストール手順を自動生成します。
"""

import os
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
from ..mini_base import MiniBase


class InstallGuideMini(MiniBase):
    """
    インストール誘導Mini
    
    ToolCheck Mini の結果に基づき、必要なツールのインストール手順を自動生成します。
    """
    
    # ツール別のインストール方法定義
    INSTALL_GUIDES = {
        "python": {
            "winget": "winget install Python.Python.3.13",
            "scoop": "scoop install python",
            "direct": "https://www.python.org/downloads/",
            "description": "Python 公式サイトからダウンロード、または winget/scoop でインストール",
            "recommended": "winget"
        },
        "pip": {
            "winget": None,  # Pythonと一緒にインストール
            "scoop": None,
            "direct": "Pythonと一緒にインストールされます",
            "description": "Pythonと一緒にインストールされます",
            "recommended": "auto"
        },
        "git": {
            "winget": "winget install Git.Git",
            "scoop": "scoop install git",
            "direct": "https://git-scm.com/download/win",
            "description": "Git 公式サイトからダウンロード、または winget/scoop でインストール",
            "recommended": "winget"
        },
        "node": {
            "winget": "winget install OpenJS.NodeJS.LTS",
            "scoop": "scoop install nodejs-lts",
            "direct": "https://nodejs.org/",
            "description": "Node.js 公式サイトからダウンロード、または winget/scoop でインストール",
            "recommended": "winget"
        },
        "npm": {
            "winget": None,  # Node.jsと一緒にインストール
            "scoop": None,
            "direct": "Node.jsと一緒にインストールされます",
            "description": "Node.jsと一緒にインストールされます",
            "recommended": "auto"
        },
        "ngrok": {
            "winget": "winget install ngrok.ngrok",
            "scoop": "scoop install ngrok",
            "direct": "https://ngrok.com/download",
            "description": "ngrok 公式サイトからダウンロード、または winget/scoop でインストール",
            "recommended": "winget"
        },
        "ffmpeg": {
            "winget": "winget install Gyan.FFmpeg",
            "scoop": "scoop install ffmpeg",
            "direct": "https://ffmpeg.org/download.html",
            "description": "FFmpeg 公式サイトからダウンロード、または winget/scoop でインストール",
            "recommended": "winget"
        },
        "7zip": {
            "winget": "winget install 7zip.7zip",
            "scoop": "scoop install 7zip",
            "direct": "https://www.7-zip.org/download.html",
            "description": "7-Zip 公式サイトからダウンロード、または winget/scoop でインストール",
            "recommended": "winget"
        },
        "powershell": {
            "winget": "winget install Microsoft.PowerShell",
            "scoop": "scoop install pwsh",
            "direct": "https://github.com/PowerShell/PowerShell/releases",
            "description": "PowerShell 7 公式サイトからダウンロード、または winget/scoop でインストール",
            "recommended": "winget"
        },
        "code": {
            "winget": "winget install Microsoft.VisualStudioCode",
            "scoop": "scoop install vscode",
            "direct": "https://code.visualstudio.com/download",
            "description": "VS Code 公式サイトからダウンロード、または winget/scoop でインストール",
            "recommended": "winget"
        },
        "cursor": {
            "winget": None,
            "scoop": None,
            "direct": "https://cursor.sh/",
            "description": "Cursor 公式サイトからダウンロード",
            "recommended": "direct"
        }
    }
    
    def __init__(self, mini_id: str = None, heartbeat_interval: int = 5, hub_api_url: str = None, skill: str = None):
        """
        InstallGuideMiniの初期化
        
        Parameters
        ----------
        mini_id : str, optional
            既存のmini_idを指定。Noneの場合は自動生成
        heartbeat_interval : int
            心拍送信間隔（秒）
        hub_api_url : str, optional
            Hub APIのURL。Noneの場合はデフォルト値を使用
        skill : str, optional
            Miniのスキル（得意分野）。デフォルトは"installguide"
        """
        super().__init__(
            mini_id=mini_id or "installguide_mini_001",
            capabilities=["heartbeat", "monitor", "task", "guide", "install"],
            heartbeat_interval=heartbeat_interval,
            hub_api_url=hub_api_url,
            skill=skill or "installguide"
        )
        self.logger.info(f"InstallGuideMini initialized (skill={self.skill})")
    
    def check_package_manager(self, manager: str) -> bool:
        """
        パッケージマネージャーの利用可能性を確認
        
        Parameters
        ----------
        manager : str
            パッケージマネージャー名（"winget", "scoop"）
        
        Returns
        -------
        bool
            利用可能な場合True
        """
        try:
            if manager == "winget":
                result = subprocess.run(
                    ["winget", "--version"],
                    capture_output=True,
                    timeout=3
                )
                return result.returncode == 0
            elif manager == "scoop":
                result = subprocess.run(
                    ["scoop", "--version"],
                    capture_output=True,
                    timeout=3,
                    shell=True
                )
                return result.returncode == 0
            return False
        except Exception:
            return False
    
    def get_available_managers(self) -> List[str]:
        """
        利用可能なパッケージマネージャーのリストを取得
        
        Returns
        -------
        List[str]
            利用可能なパッケージマネージャーのリスト
        """
        available = []
        if self.check_package_manager("winget"):
            available.append("winget")
        if self.check_package_manager("scoop"):
            available.append("scoop")
        return available
    
    def generate_install_guide(self, tool_name: str, preferred_method: Optional[str] = None) -> Dict[str, Any]:
        """
        ツールのインストール手順を生成
        
        Parameters
        ----------
        tool_name : str
            ツール名
        preferred_method : Optional[str]
            優先するインストール方法（"winget", "scoop", "direct"）
        
        Returns
        -------
        Dict[str, Any]
            インストール手順
            {
                "tool": str,
                "methods": Dict[str, str],
                "recommended": str,
                "available_managers": List[str],
                "commands": List[str]
            }
        """
        guide = self.INSTALL_GUIDES.get(tool_name)
        if not guide:
            return {
                "tool": tool_name,
                "error": f"Unknown tool: {tool_name}"
            }
        
        available_managers = self.get_available_managers()
        
        # 推奨方法を決定
        recommended = preferred_method or guide.get("recommended", "direct")
        
        # auto の場合は利用可能なマネージャーから選択
        if recommended == "auto":
            if available_managers:
                recommended = available_managers[0]
            else:
                recommended = "direct"
        
        # コマンドリストを生成
        commands = []
        
        # winget コマンド
        if guide.get("winget") and "winget" in available_managers:
            commands.append({
                "method": "winget",
                "command": guide["winget"],
                "description": "Winget を使用してインストール"
            })
        
        # scoop コマンド
        if guide.get("scoop") and "scoop" in available_managers:
            commands.append({
                "method": "scoop",
                "command": guide["scoop"],
                "description": "Scoop を使用してインストール"
            })
        
        # direct download
        if guide.get("direct"):
            commands.append({
                "method": "direct",
                "url": guide["direct"],
                "description": guide.get("description", "公式サイトからダウンロード")
            })
        
        return {
            "tool": tool_name,
            "methods": {
                "winget": guide.get("winget"),
                "scoop": guide.get("scoop"),
                "direct": guide.get("direct")
            },
            "recommended": recommended,
            "available_managers": available_managers,
            "commands": commands,
            "description": guide.get("description", "")
        }
    
    def generate_guides_for_missing_tools(self, missing_tools: List[str], preferred_method: Optional[str] = None) -> Dict[str, Any]:
        """
        欠落ツールのインストール手順を一括生成
        
        Parameters
        ----------
        missing_tools : List[str]
            欠落ツールのリスト
        preferred_method : Optional[str]
            優先するインストール方法
        
        Returns
        -------
        Dict[str, Any]
            全ツールのインストール手順
            {
                "timestamp": str,
                "missing_tools": List[str],
                "guides": Dict[str, Dict],
                "batch_commands": List[str]
            }
        """
        guides = {}
        batch_commands = []
        
        available_managers = self.get_available_managers()
        
        for tool_name in missing_tools:
            guide = self.generate_install_guide(tool_name, preferred_method)
            guides[tool_name] = guide
            
            # バッチコマンドを生成（推奨方法）
            recommended = guide.get("recommended", "direct")
            if recommended == "winget" and guide.get("methods", {}).get("winget"):
                batch_commands.append(guide["methods"]["winget"])
            elif recommended == "scoop" and guide.get("methods", {}).get("scoop"):
                batch_commands.append(guide["methods"]["scoop"])
        
        return {
            "timestamp": datetime.now().isoformat(),
            "missing_tools": missing_tools,
            "guides": guides,
            "batch_commands": batch_commands,
            "available_managers": available_managers
        }
    
    def get_missing_tools_from_toolcheck(self) -> List[str]:
        """
        ToolCheck Mini から欠落ツールのリストを取得
        
        Returns
        -------
        List[str]
            欠落ツールのリスト
        """
        try:
            # ToolCheck Mini をインポート
            from .toolcheck_mini import ToolCheckMini
            
            # ToolCheck Mini インスタンスを作成
            toolcheck = ToolCheckMini()
            
            # 全ツールをチェック
            result = toolcheck.check_all_tools()
            
            # 欠落ツールを返す
            return result.get("missing", [])
        
        except Exception as e:
            self.logger.warning(f"Failed to get missing tools from ToolCheck Mini: {e}")
            return []
    
    def handle_task_commander(self, task: str, **kwargs) -> Dict[str, Any]:
        """
        Commander形式のタスク処理
        
        Parameters
        ----------
        task : str
            タスク名（"guide", "guide_all", "batch", "auto"）
        **kwargs
            追加パラメータ（tool, missing_tools, preferred_method など）
        
        Returns
        -------
        Dict[str, Any]
            処理結果（Commander形式）
        """
        if task == "guide":
            # 特定のツールのインストール手順を生成
            tool_name = kwargs.get("tool")
            if not tool_name:
                return {
                    "mini": "installguide",
                    "task": "guide",
                    "status": "error",
                    "error": "tool parameter is required"
                }
            
            preferred_method = kwargs.get("preferred_method")
            result = self.generate_install_guide(tool_name, preferred_method)
            
            return {
                "mini": "installguide",
                "task": "guide",
                "status": "ok",
                "result": result
            }
        
        if task == "guide_all" or task == "auto":
            # 欠落ツールのインストール手順を一括生成
            # auto の場合は ToolCheck Mini から自動取得
            if task == "auto":
                missing_tools = self.get_missing_tools_from_toolcheck()
            else:
                missing_tools = kwargs.get("missing_tools", [])
            
            if not missing_tools:
                return {
                    "mini": "installguide",
                    "task": task,
                    "status": "ok",
                    "message": "欠落ツールはありません",
                    "result": {
                        "missing_tools": [],
                        "guides": {}
                    }
                }
            
            preferred_method = kwargs.get("preferred_method")
            result = self.generate_guides_for_missing_tools(missing_tools, preferred_method)
            
            return {
                "mini": "installguide",
                "task": task,
                "status": "ok",
                "result": result
            }
        
        if task == "batch":
            # バッチインストールコマンドを生成
            missing_tools = kwargs.get("missing_tools", [])
            
            # missing_tools が指定されていない場合は ToolCheck Mini から取得
            if not missing_tools:
                missing_tools = self.get_missing_tools_from_toolcheck()
            
            if not missing_tools:
                return {
                    "mini": "installguide",
                    "task": "batch",
                    "status": "ok",
                    "message": "インストールが必要なツールはありません",
                    "result": {
                        "batch_commands": [],
                        "available_managers": self.get_available_managers()
                    }
                }
            
            preferred_method = kwargs.get("preferred_method", "winget")
            guides_result = self.generate_guides_for_missing_tools(missing_tools, preferred_method)
            
            return {
                "mini": "installguide",
                "task": "batch",
                "status": "ok",
                "result": {
                    "batch_commands": guides_result["batch_commands"],
                    "available_managers": guides_result["available_managers"],
                    "missing_tools": missing_tools
                }
            }
        
        return {
            "mini": "installguide",
            "task": task,
            "status": "unknown_task"
        }


def main():
    """テスト実行"""
    mini = InstallGuideMini()
    
    print("=" * 60)
    print("InstallGuide Mini - インストール手順生成テスト")
    print("=" * 60)
    print()
    
    # 利用可能なパッケージマネージャーを確認
    available = mini.get_available_managers()
    print(f"利用可能なパッケージマネージャー: {available}")
    print()
    
    # テストツールのインストール手順を生成
    test_tools = ["python", "git", "ngrok"]
    
    for tool_name in test_tools:
        print(f"📦 {tool_name}:")
        guide = mini.generate_install_guide(tool_name)
        print(f"  推奨方法: {guide.get('recommended')}")
        print(f"  手順数: {len(guide.get('commands', []))}")
        print()


if __name__ == "__main__":
    main()

