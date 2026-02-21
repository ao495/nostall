"""
sandbox.py
安全・高速・タイムアウト付きの実行エンジン
"""
import subprocess
import tempfile
import os
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime


class SandboxExecutor:
    """
    安全なコード実行サンドボックス
    
    - Python / PowerShell 対応
    - タイムアウト制御（3秒）
    - 一時ディレクトリで実行（安全）
    - stdout / stderr / returncode 取得
    """
    
    DEFAULT_TIMEOUT = 3.0  # デフォルトタイムアウト（秒）
    
    def __init__(self, timeout: float = DEFAULT_TIMEOUT):
        """
        Parameters
        ----------
        timeout : float
            実行タイムアウト（秒）
        """
        self.timeout = timeout
    
    def execute_python(self, code: str, timeout: Optional[float] = None) -> Dict[str, Any]:
        """
        Pythonコードを実行
        
        Parameters
        ----------
        code : str
            実行するPythonコード
        timeout : Optional[float]
            タイムアウト（Noneの場合はデフォルト値を使用）
            
        Returns
        -------
        Dict[str, Any]
            実行結果
            {
                "stdout": str,
                "stderr": str,
                "returncode": int,
                "success": bool,
                "error": Optional[str]
            }
        """
        timeout_sec = timeout if timeout is not None else self.timeout
        
        try:
            # 一時ディレクトリで実行
            with tempfile.TemporaryDirectory() as tmpdir:
                # Pythonコードを実行
                result = subprocess.run(
                    ["python", "-c", code],
                    capture_output=True,
                    text=True,
                    timeout=timeout_sec,
                    cwd=tmpdir,
                    encoding="utf-8",
                    errors="replace"
                )
                
                return {
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "returncode": result.returncode,
                    "success": result.returncode == 0,
                    "error": None
                }
                
        except subprocess.TimeoutExpired:
            return {
                "stdout": "",
                "stderr": f"Execution timeout after {timeout_sec} seconds",
                "returncode": -1,
                "success": False,
                "error": "timeout"
            }
        except Exception as e:
            return {
                "stdout": "",
                "stderr": str(e),
                "returncode": -1,
                "success": False,
                "error": str(e)
            }
    
    def execute_powershell(self, code: str, timeout: Optional[float] = None) -> Dict[str, Any]:
        """
        PowerShellコードを実行
        
        Parameters
        ----------
        code : str
            実行するPowerShellコード
        timeout : Optional[float]
            タイムアウト（Noneの場合はデフォルト値を使用）
            
        Returns
        -------
        Dict[str, Any]
            実行結果
            {
                "stdout": str,
                "stderr": str,
                "returncode": int,
                "success": bool,
                "error": Optional[str]
            }
        """
        timeout_sec = timeout if timeout is not None else self.timeout
        
        try:
            # 一時ディレクトリで実行
            with tempfile.TemporaryDirectory() as tmpdir:
                # PowerShellコードを実行
                # -NoProfile: プロファイルを読み込まない（高速化）
                # -Command: コマンドを実行
                result = subprocess.run(
                    ["powershell", "-NoProfile", "-Command", code],
                    capture_output=True,
                    text=True,
                    timeout=timeout_sec,
                    cwd=tmpdir,
                    encoding="utf-8",
                    errors="replace"
                )
                
                return {
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "returncode": result.returncode,
                    "success": result.returncode == 0,
                    "error": None
                }
                
        except subprocess.TimeoutExpired:
            return {
                "stdout": "",
                "stderr": f"Execution timeout after {timeout_sec} seconds",
                "returncode": -1,
                "success": False,
                "error": "timeout"
            }
        except Exception as e:
            return {
                "stdout": "",
                "stderr": str(e),
                "returncode": -1,
                "success": False,
                "error": str(e)
            }
    
    def execute(self, language: str, code: str, timeout: Optional[float] = None) -> Dict[str, Any]:
        """
        言語を指定してコードを実行
        
        Parameters
        ----------
        language : str
            言語（"python" または "powershell"）
        code : str
            実行するコード
        timeout : Optional[float]
            タイムアウト（Noneの場合はデフォルト値を使用）
            
        Returns
        -------
        Dict[str, Any]
            実行結果
        """
        language_lower = language.lower()
        
        if language_lower == "python":
            return self.execute_python(code, timeout)
        elif language_lower in ("powershell", "ps", "pwsh"):
            return self.execute_powershell(code, timeout)
        else:
            return {
                "stdout": "",
                "stderr": f"Unsupported language: {language}",
                "returncode": -1,
                "success": False,
                "error": f"Unsupported language: {language}"
            }







