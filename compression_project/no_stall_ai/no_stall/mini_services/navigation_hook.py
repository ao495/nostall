"""
navigation_hook.py
cwd（フォルダ移動）監視フック

作業ディレクトリの変化を自動的にLoggerMiniに記録します。
"""

import os
import threading
import time
from typing import Optional
from pathlib import Path


class NavigationHook:
    """
    作業ディレクトリの変化を監視するフック
    """
    
    def __init__(self, logger_mini=None, check_interval: float = 1.0):
        """
        Parameters
        ----------
        logger_mini : LoggerMini, optional
            LoggerMiniインスタンス
        check_interval : float
            チェック間隔（秒）
        """
        self.logger_mini = logger_mini
        self.check_interval = check_interval
        self.current_cwd = os.getcwd()
        self._monitor_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._monitoring = False
    
    def set_logger(self, logger_mini):
        """LoggerMiniインスタンスを設定"""
        self.logger_mini = logger_mini
    
    def start_monitoring(self):
        """cwd監視を開始"""
        if self._monitoring:
            return
        
        self._monitoring = True
        self._stop_event.clear()
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop,
            daemon=True
        )
        self._monitor_thread.start()
    
    def stop_monitoring(self):
        """cwd監視を停止"""
        if not self._monitoring:
            return
        
        self._monitoring = False
        self._stop_event.set()
        if self._monitor_thread:
            self._monitor_thread.join(timeout=2)
    
    def _monitor_loop(self):
        """監視ループ"""
        while not self._stop_event.is_set():
            try:
                current = os.getcwd()
                
                # cwdが変化した場合
                if current != self.current_cwd:
                    old_cwd = self.current_cwd
                    self.current_cwd = current
                    
                    # LoggerMiniに記録
                    if self.logger_mini:
                        try:
                            self.logger_mini.log_navigation(
                                path=current,
                                reason="cd",
                                source="navigation_hook"
                            )
                        except Exception as e:
                            # LoggerMiniへの送信が失敗しても監視は続行
                            print(f"[NavigationHook] Failed to log navigation: {e}")
                
                time.sleep(self.check_interval)
            
            except Exception as e:
                # 監視中のエラーはログに記録して続行
                if self.logger_mini:
                    try:
                        self.logger_mini.log_error(
                            message=f"Navigation monitoring error: {str(e)}",
                            context={"error_type": type(e).__name__},
                            source="navigation_hook"
                        )
                    except Exception:
                        pass
                time.sleep(self.check_interval)
    
    def log_current_navigation(self, reason: str = "cd"):
        """
        現在のcwdを手動でログに記録
        
        Parameters
        ----------
        reason : str
            移動理由
        """
        if self.logger_mini:
            try:
                current = os.getcwd()
                self.logger_mini.log_navigation(
                    path=current,
                    reason=reason,
                    source="navigation_hook"
                )
                self.current_cwd = current
            except Exception as e:
                print(f"[NavigationHook] Failed to log navigation: {e}")


# グローバルインスタンス
_global_navigation_hook: Optional[NavigationHook] = None


def get_navigation_hook(logger_mini=None, check_interval: float = 1.0) -> NavigationHook:
    """
    グローバルNavigationHookインスタンスを取得
    
    Parameters
    ----------
    logger_mini : LoggerMini, optional
        LoggerMiniインスタンス
    check_interval : float
        チェック間隔（秒）
    
    Returns
    -------
    NavigationHook
        NavigationHookインスタンス
    """
    global _global_navigation_hook
    
    if _global_navigation_hook is None:
        _global_navigation_hook = NavigationHook(logger_mini, check_interval)
    
    if logger_mini:
        _global_navigation_hook.set_logger(logger_mini)
    
    return _global_navigation_hook


def start_navigation_monitoring(logger_mini=None, check_interval: float = 1.0):
    """
    cwd監視を開始
    
    Parameters
    ----------
    logger_mini : LoggerMini, optional
        LoggerMiniインスタンス
    check_interval : float
        チェック間隔（秒）
    """
    hook = get_navigation_hook(logger_mini, check_interval)
    hook.start_monitoring()


def stop_navigation_monitoring():
    """cwd監視を停止"""
    global _global_navigation_hook
    
    if _global_navigation_hook:
        _global_navigation_hook.stop_monitoring()


def set_logger_mini(logger_mini):
    """
    LoggerMiniインスタンスを設定
    
    Parameters
    ----------
    logger_mini : LoggerMini
        LoggerMiniインスタンス
    """
    global _global_navigation_hook
    
    if _global_navigation_hook is None:
        _global_navigation_hook = NavigationHook(logger_mini)
    else:
        _global_navigation_hook.set_logger(logger_mini)











