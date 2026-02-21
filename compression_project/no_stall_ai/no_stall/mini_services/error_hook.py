"""
error_hook.py
Python側のエラー捕捉フック

Pythonの例外を自動的にLoggerMiniに送信します。
"""

import sys
import traceback
from typing import Optional
from pathlib import Path


class ErrorHook:
    """
    Python例外をLoggerMiniに送信するフック
    """
    
    def __init__(self, logger_mini=None):
        """
        Parameters
        ----------
        logger_mini : LoggerMini, optional
            LoggerMiniインスタンス。Noneの場合は後で設定
        """
        self.logger_mini = logger_mini
        self.original_excepthook = sys.excepthook
        self._installed = False
    
    def set_logger(self, logger_mini):
        """LoggerMiniインスタンスを設定"""
        self.logger_mini = logger_mini
    
    def install(self):
        """エラーフックをインストール"""
        if self._installed:
            return
        
        sys.excepthook = self._error_handler
        self._installed = True
    
    def uninstall(self):
        """エラーフックをアンインストール"""
        if not self._installed:
            return
        
        sys.excepthook = self.original_excepthook
        self._installed = False
    
    def _error_handler(self, exc_type, exc_value, exc_traceback):
        """
        例外ハンドラー
        
        Parameters
        ----------
        exc_type : type
            例外の型
        exc_value : Exception
            例外の値
        exc_traceback : traceback
            トレースバック
        """
        # 元のハンドラーを実行（標準エラー出力に表示）
        self.original_excepthook(exc_type, exc_value, exc_traceback)
        
        # LoggerMiniに送信
        if self.logger_mini:
            try:
                import os
                
                # トレースバックを文字列化
                tb_lines = traceback.format_exception(exc_type, exc_value, exc_traceback)
                tb_text = "".join(tb_lines)
                
                # コンテキスト情報を収集
                context = {
                    "exception_type": exc_type.__name__,
                    "exception_message": str(exc_value),
                    "traceback": tb_text,
                    "cwd": os.getcwd(),
                    "python_version": sys.version,
                }
                
                # 最後のフレーム情報を追加
                if exc_traceback:
                    last_frame = exc_traceback.tb_frame
                    if last_frame:
                        context["file"] = last_frame.f_code.co_filename
                        context["line"] = last_frame.f_lineno
                        context["function"] = last_frame.f_code.co_name
                
                # LoggerMiniにログ送信
                self.logger_mini.log_error(
                    message=f"{exc_type.__name__}: {str(exc_value)}",
                    context=context,
                    source="python"
                )
            except Exception as e:
                # LoggerMiniへの送信が失敗しても、元のエラー処理は続行
                print(f"[ErrorHook] Failed to log error to LoggerMini: {e}", file=sys.stderr)


# グローバルインスタンス
_global_hook: Optional[ErrorHook] = None


def install_error_hook(logger_mini=None):
    """
    グローバルエラーフックをインストール
    
    Parameters
    ----------
    logger_mini : LoggerMini, optional
        LoggerMiniインスタンス。Noneの場合は後で設定可能
    """
    global _global_hook
    
    if _global_hook is None:
        _global_hook = ErrorHook(logger_mini)
    
    if logger_mini:
        _global_hook.set_logger(logger_mini)
    
    _global_hook.install()


def uninstall_error_hook():
    """グローバルエラーフックをアンインストール"""
    global _global_hook
    
    if _global_hook:
        _global_hook.uninstall()


def set_logger_mini(logger_mini):
    """
    LoggerMiniインスタンスを設定
    
    Parameters
    ----------
    logger_mini : LoggerMini
        LoggerMiniインスタンス
    """
    global _global_hook
    
    if _global_hook is None:
        _global_hook = ErrorHook(logger_mini)
        _global_hook.install()
    else:
        _global_hook.set_logger(logger_mini)











