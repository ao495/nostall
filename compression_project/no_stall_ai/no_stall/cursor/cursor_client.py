"""
cursor_client.py
Cursor Client - Cursorエディタにdiffを適用するためのAPIラッパー

Cursor CLIまたはEditor API経由でdiffを適用する。
"""

import subprocess
import tempfile
import logging
import os
from pathlib import Path
from typing import Optional

logger = logging.getLogger("cursor.client")


class CursorClient:
    """
    Cursor Client
    
    Cursorエディタにdiffを適用するためのクライアント。
    """
    
    def __init__(
        self,
        cursor_cli_path: Optional[str] = None,
        editor_api_url: Optional[str] = None,
    ):
        """
        初期化
        
        Parameters
        ----------
        cursor_cli_path : str, optional
            Cursor CLIのパス。Noneの場合は"cursor"をデフォルトとして使用
        editor_api_url : str, optional
            Cursor Editor APIのURL。Noneの場合はCLI版を使用
        """
        self.cursor_cli_path = cursor_cli_path or "cursor"
        self.editor_api_url = editor_api_url
        self.logger = logger
        
        if self.editor_api_url:
            self.logger.info(f"CursorClient initialized: Editor API mode ({self.editor_api_url})")
        else:
            self.logger.info(f"CursorClient initialized: CLI mode ({self.cursor_cli_path})")
    
    def apply_diff(self, diff_text: str, workspace_path: Optional[str] = None) -> bool:
        """
        diffをCursorに適用
        
        Parameters
        ----------
        diff_text : str
            UNIFIED DIFF形式のパッチテキスト
        workspace_path : str, optional
            ワークスペースのパス。Noneの場合はカレントディレクトリ
        
        Returns
        -------
        bool
            適用成功時True、失敗時False
        """
        try:
            if self.editor_api_url:
                return self._apply_via_api(diff_text, workspace_path)
            else:
                return self._apply_via_cli(diff_text, workspace_path)
        except Exception as e:
            self.logger.error(f"Failed to apply diff: {e}")
            return False
    
    def _apply_via_cli(self, diff_text: str, workspace_path: Optional[str] = None) -> bool:
        """
        CLI経由でdiffを適用
        
        Parameters
        ----------
        diff_text : str
            UNIFIED DIFF形式のパッチテキスト
        workspace_path : str, optional
            ワークスペースのパス
        
        Returns
        -------
        bool
            適用成功時True
        """
        # 一時ファイルにdiffを書き込む
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".patch",
            delete=False,
            encoding="utf-8",
        ) as f:
            f.write(diff_text)
            patch_path = f.name
        
        try:
            # ワークスペースパスを設定
            cwd = workspace_path if workspace_path else os.getcwd()
            
            # Cursor CLIでdiffを適用
            # 注意: 実際のCursor CLIコマンドは環境によって異なる可能性があります
            # 例: cursor apply-diff, cursor patch, cursor apply など
            
            # 方法1: patchコマンド経由（Cursorがpatchをサポートする場合）
            result = subprocess.run(
                [self.cursor_cli_path, "apply", patch_path],
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=30,
            )
            
            if result.returncode == 0:
                self.logger.info(f"Diff applied successfully via CLI: {patch_path}")
                return True
            else:
                self.logger.warning(f"Cursor CLI returned non-zero exit code: {result.stderr}")
                
                # フォールバック: 標準のpatchコマンドを使用
                return self._apply_via_patch_command(diff_text, workspace_path)
        finally:
            # 一時ファイルを削除
            try:
                os.unlink(patch_path)
            except Exception:
                pass
    
    def _apply_via_patch_command(
        self,
        diff_text: str,
        workspace_path: Optional[str] = None,
    ) -> bool:
        """
        標準のpatchコマンド経由でdiffを適用（フォールバック）
        
        Parameters
        ----------
        diff_text : str
            UNIFIED DIFF形式のパッチテキスト
        workspace_path : str, optional
            ワークスペースのパス
        
        Returns
        -------
        bool
            適用成功時True
        """
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".patch",
            delete=False,
            encoding="utf-8",
        ) as f:
            f.write(diff_text)
            patch_path = f.name
        
        try:
            cwd = workspace_path if workspace_path else os.getcwd()
            
            # 標準のpatchコマンドを使用
            result = subprocess.run(
                ["patch", "-p1", "-i", patch_path],
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=30,
            )
            
            if result.returncode == 0:
                self.logger.info(f"Diff applied successfully via patch command: {patch_path}")
                return True
            else:
                self.logger.error(f"patch command failed: {result.stderr}")
                return False
        finally:
            try:
                os.unlink(patch_path)
            except Exception:
                pass
    
    def _apply_via_api(
        self,
        diff_text: str,
        workspace_path: Optional[str] = None,
    ) -> bool:
        """
        Editor API経由でdiffを適用
        
        Parameters
        ----------
        diff_text : str
            UNIFIED DIFF形式のパッチテキスト
        workspace_path : str, optional
            ワークスペースのパス
        
        Returns
        -------
        bool
            適用成功時True
        """
        try:
            import requests
            
            response = requests.post(
                f"{self.editor_api_url}/api/apply-diff",
                json={
                    "diff": diff_text,
                    "workspace_path": workspace_path,
                },
                timeout=30,
            )
            
            response.raise_for_status()
            result = response.json()
            
            if result.get("status") == "ok":
                self.logger.info("Diff applied successfully via Editor API")
                return True
            else:
                self.logger.error(f"Editor API returned error: {result.get('message')}")
                return False
        except ImportError:
            self.logger.error("requests library not available for API mode")
            return False
        except Exception as e:
            self.logger.error(f"Editor API request failed: {e}")
            return False














