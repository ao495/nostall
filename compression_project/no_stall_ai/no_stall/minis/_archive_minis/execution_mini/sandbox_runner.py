"""sandbox_runner.py - 安全なPython実行環境"""

import subprocess
import tempfile
import json
import time
import os
import signal
from pathlib import Path
from typing import Dict, Any, Optional

# 実行タイムアウト（デフォルト10秒）
DEFAULT_TIMEOUT = 10

# 禁止されたモジュール・関数（セキュリティ対策）
FORBIDDEN_IMPORTS = [
    "os.system",
    "subprocess",
    "eval",
    "exec",
    "__import__",
    "open",
    "file",
    "input",
    "raw_input"
]

FORBIDDEN_PATTERNS = [
    "import os",
    "import subprocess",
    "import sys",
    "eval(",
    "exec(",
    "__import__",
    "open(",
    "file(",
    "input(",
    "raw_input("
]


def check_code_safety(code: str) -> tuple[bool, Optional[str]]:
    """
    コードの安全性をチェック
    
    Returns
    -------
    tuple[bool, Optional[str]]
        (is_safe, error_message)
    """
    code_lower = code.lower()
    
    # 禁止パターンのチェック
    for pattern in FORBIDDEN_PATTERNS:
        if pattern.lower() in code_lower:
            return False, f"Forbidden pattern detected: {pattern}"
    
    # 危険な文字列のチェック
    dangerous_strings = ["rm -rf", "del /f", "taskkill", "shutdown"]
    for dangerous in dangerous_strings:
        if dangerous.lower() in code_lower:
            return False, f"Dangerous command detected: {dangerous}"
    
    return True, None


def run_code_safely(code: str, timeout: int = DEFAULT_TIMEOUT) -> Dict[str, Any]:
    """
    LLM生成コードを安全に実行する
    
    Parameters
    ----------
    code : str
        実行するPythonコード
    timeout : int
        タイムアウト時間（秒）
    
    Returns
    -------
    Dict[str, Any]
        実行結果
    """
    # 安全性チェック
    is_safe, error_msg = check_code_safety(code)
    if not is_safe:
        return {
            "status": "rejected",
            "error": error_msg,
            "elapsed": 0.0
        }
    
    # 一時ファイルを作成
    temp_file = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write(code)
            temp_file = f.name
        
        start_time = time.time()
        
        try:
            # サブプロセスで実行
            proc = subprocess.Popen(
                ["python", temp_file],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                preexec_fn=os.setsid if hasattr(os, "setsid") else None,
                cwd=tempfile.gettempdir()  # 一時ディレクトリで実行
            )
            
            stdout, stderr = proc.communicate(timeout=timeout)
            elapsed = round(time.time() - start_time, 3)
            
            return {
                "status": "ok",
                "stdout": stdout.decode("utf-8", errors="replace").strip(),
                "stderr": stderr.decode("utf-8", errors="replace").strip(),
                "exit_code": proc.returncode,
                "elapsed": elapsed,
                "code_path": temp_file
            }
        
        except subprocess.TimeoutExpired:
            # タイムアウト時はプロセスを強制終了
            try:
                if hasattr(os, "setsid"):
                    os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                else:
                    proc.terminate()
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            
            return {
                "status": "timeout",
                "elapsed": timeout,
                "error": f"Execution exceeded timeout of {timeout} seconds"
            }
        
        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
                "elapsed": round(time.time() - start_time, 3)
            }
    
    finally:
        # 一時ファイルを削除
        if temp_file and os.path.exists(temp_file):
            try:
                os.unlink(temp_file)
            except Exception:
                pass


def run_code_with_input(code: str, input_data: Optional[str] = None, timeout: int = DEFAULT_TIMEOUT) -> Dict[str, Any]:
    """
    標準入力を受け取るコードを実行する（より高度な用途）
    
    Parameters
    ----------
    code : str
        実行するPythonコード
    input_data : Optional[str]
        標準入力データ
    timeout : int
        タイムアウト時間（秒）
    
    Returns
    -------
    Dict[str, Any]
        実行結果
    """
    # 安全性チェック
    is_safe, error_msg = check_code_safety(code)
    if not is_safe:
        return {
            "status": "rejected",
            "error": error_msg,
            "elapsed": 0.0
        }
    
    temp_file = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write(code)
            temp_file = f.name
        
        start_time = time.time()
        
        try:
            proc = subprocess.Popen(
                ["python", temp_file],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                stdin=subprocess.PIPE if input_data else None,
                preexec_fn=os.setsid if hasattr(os, "setsid") else None,
                cwd=tempfile.gettempdir()
            )
            
            if input_data:
                stdout, stderr = proc.communicate(input=input_data.encode("utf-8"), timeout=timeout)
            else:
                stdout, stderr = proc.communicate(timeout=timeout)
            
            elapsed = round(time.time() - start_time, 3)
            
            return {
                "status": "ok",
                "stdout": stdout.decode("utf-8", errors="replace").strip(),
                "stderr": stderr.decode("utf-8", errors="replace").strip(),
                "exit_code": proc.returncode,
                "elapsed": elapsed,
                "code_path": temp_file
            }
        
        except subprocess.TimeoutExpired:
            try:
                if hasattr(os, "setsid"):
                    os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                else:
                    proc.terminate()
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            
            return {
                "status": "timeout",
                "elapsed": timeout,
                "error": f"Execution exceeded timeout of {timeout} seconds"
            }
        
        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
                "elapsed": round(time.time() - start_time, 3)
            }
    
    finally:
        if temp_file and os.path.exists(temp_file):
            try:
                os.unlink(temp_file)
            except Exception:
                pass

