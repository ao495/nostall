"""
command_hook.py
コマンド実行フック

コマンドの実行結果を自動的にLoggerMiniに送信します。
"""

import subprocess
import os
from typing import Optional, Dict, Any
from pathlib import Path


class CommandHook:
    """
    コマンド実行をLoggerMiniに記録するフック
    """
    
    def __init__(self, logger_mini=None):
        """
        Parameters
        ----------
        logger_mini : LoggerMini, optional
            LoggerMiniインスタンス
        """
        self.logger_mini = logger_mini
    
    def set_logger(self, logger_mini):
        """LoggerMiniインスタンスを設定"""
        self.logger_mini = logger_mini
    
    def run(self, command: str, cwd: Optional[str] = None, shell: bool = True, **kwargs) -> subprocess.CompletedProcess:
        """
        コマンドを実行し、結果をLoggerMiniに記録
        
        Parameters
        ----------
        command : str
            実行するコマンド
        cwd : str, optional
            作業ディレクトリ
        shell : bool
            shell経由で実行するか
        **kwargs
            subprocess.run のその他の引数
        
        Returns
        -------
        subprocess.CompletedProcess
            実行結果
        """
        if cwd is None:
            cwd = os.getcwd()
        
        try:
            # コマンドを実行
            result = subprocess.run(
                command,
                cwd=cwd,
                shell=shell,
                capture_output=True,
                text=True,
                **kwargs
            )
            
            # LoggerMiniに記録
            if self.logger_mini:
                try:
                    stderr_text = result.stderr if result.stderr else None
                    
                    self.logger_mini.log_command(
                        command=command,
                        cwd=cwd,
                        exit_code=result.returncode,
                        stderr=stderr_text,
                        shell="python" if not shell else "shell"
                    )
                    
                    # エラーが発生した場合、エラーログも記録
                    if result.returncode != 0:
                        error_context = {
                            "command": command,
                            "cwd": cwd,
                            "stdout": result.stdout[:500] if result.stdout else None,  # 最初の500文字
                            "stderr": stderr_text[:500] if stderr_text else None,
                        }
                        
                        self.logger_mini.log_error(
                            message=f"Command failed with exit code {result.returncode}",
                            context=error_context,
                            source="command_hook"
                        )
                except Exception as e:
                    # LoggerMiniへの送信が失敗しても、コマンド実行は続行
                    print(f"[CommandHook] Failed to log command: {e}")
            
            return result
        
        except Exception as e:
            # コマンド実行自体が失敗した場合
            if self.logger_mini:
                try:
                    error_context = {
                        "command": command,
                        "cwd": cwd,
                        "exception": str(e),
                    }
                    
                    self.logger_mini.log_error(
                        message=f"Command execution failed: {str(e)}",
                        context=error_context,
                        source="command_hook"
                    )
                except Exception:
                    pass
            
            raise


# グローバルインスタンス
_global_command_hook: Optional[CommandHook] = None


def get_command_hook(logger_mini=None) -> CommandHook:
    """
    グローバルCommandHookインスタンスを取得
    
    Parameters
    ----------
    logger_mini : LoggerMini, optional
        LoggerMiniインスタンス
    
    Returns
    -------
    CommandHook
        CommandHookインスタンス
    """
    global _global_command_hook
    
    if _global_command_hook is None:
        _global_command_hook = CommandHook(logger_mini)
    
    if logger_mini:
        _global_command_hook.set_logger(logger_mini)
    
    return _global_command_hook


def set_logger_mini(logger_mini):
    """
    LoggerMiniインスタンスを設定
    
    Parameters
    ----------
    logger_mini : LoggerMini
        LoggerMiniインスタンス
    """
    global _global_command_hook
    
    if _global_command_hook is None:
        _global_command_hook = CommandHook(logger_mini)
    else:
        _global_command_hook.set_logger(logger_mini)











