"""
navigation_watch.py
cwd（フォルダ移動）常時監視

起動時に読み込まれて、作業ディレクトリの変化を自動的にLoggerMiniに記録します。
"""

import os
import threading
import time
from typing import Optional
from pathlib import Path
import sys

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

try:
    from no_stall.mini_services.logger_mini import LoggerMini, LoggerConfig
except ImportError:
    LoggerMini = None

# ProjectMapMiniのインポート（オプション）
try:
    from no_stall.mini_services.project_map_mini import ProjectMapMini
    PROJECT_MAP_AVAILABLE = True
except ImportError:
    PROJECT_MAP_AVAILABLE = False
    ProjectMapMini = None


class NavigationWatcher:
    """
    cwd（作業ディレクトリ）の常時監視
    
    起動時に自動的に開始され、cwdの変化をLoggerMiniに記録します。
    """
    
    def __init__(self, logger_mini: Optional[LoggerMini] = None, check_interval: float = 1.0):
        """
        Parameters
        ----------
        logger_mini : LoggerMini, optional
            LoggerMiniインスタンス。Noneの場合は自動初期化
        check_interval : float
            チェック間隔（秒）
        """
        if logger_mini is None:
            if LoggerMini is None:
                self.logger_mini = None
            else:
                base_dir = Path(__file__).resolve().parents[2]
                self.logger_mini = LoggerMini(LoggerConfig(base_dir=base_dir))
        else:
            self.logger_mini = logger_mini
        
        self.check_interval = check_interval
        self.current_cwd = os.getcwd()
        self._monitor_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._monitoring = False
        self._last_logged_cwd = self.current_cwd
    
    def start(self):
        """監視を開始"""
        if self._monitoring:
            return
        
        if self.logger_mini is None:
            return
        
        self._monitoring = True
        self._stop_event.clear()
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop,
            daemon=True,
            name="NavigationWatcher"
        )
        self._monitor_thread.start()
    
    def stop(self):
        """監視を停止"""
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
                            # プロジェクト名を推測（パスから）
                            project_name = self._guess_project_name(current)
                            
                            self.logger_mini.log_navigation(
                                path=current,
                                reason="cd",
                                source="navigation_watch"
                            )
                            
                            self._last_logged_cwd = current
                        except Exception as e:
                            # LoggerMiniへの送信が失敗しても監視は続行
                            pass
                
                time.sleep(self.check_interval)
            
            except Exception:
                # 監視中のエラーは無視して続行
                time.sleep(self.check_interval)
    
    def _guess_project_name(self, path: str) -> Optional[str]:
        """
        パスからプロジェクト名を推測
        
        ProjectMapMiniが利用可能な場合はそれを使用し、
        そうでない場合はキーワードベースの推測を行う。
        
        Parameters
        ----------
        path : str
            パス
        
        Returns
        -------
        Optional[str]
            推測されたプロジェクト名
        """
        try:
            path_obj = Path(path)
            
            # ProjectMapMiniが利用可能な場合はそれを使用
            if PROJECT_MAP_AVAILABLE and ProjectMapMini is not None:
                try:
                    # ProjectMapMiniのインスタンスを作成（必要に応じて）
                    # ここでは静的メソッドまたはシングルトンを使用する想定
                    # 実際の実装に合わせて調整が必要
                    pass  # TODO: ProjectMapMiniの実装に合わせて調整
                except Exception:
                    pass  # フォールバック: キーワードベースの推測
            
            # キーワードベースの推測（フォールバック）
            project_keywords = [
                "yearend_mini", "compression_project", "no_stall_ai",
                "flux_pro", "reinforcement", "project"
            ]
            
            for keyword in project_keywords:
                if keyword in path.lower():
                    # 親ディレクトリ名を取得
                    parts = path_obj.parts
                    for i, part in enumerate(parts):
                        if keyword in part.lower():
                            return part
            
            # 見つからない場合は最後のディレクトリ名
            return path_obj.name
        
        except Exception:
            return None
    
    def get_current_context(self) -> dict:
        """
        現在のコンテキスト情報を取得
        
        Returns
        -------
        dict
            コンテキスト情報
            {
                "cwd": str,
                "project": Optional[str]
            }
        """
        current = os.getcwd()
        project = self._guess_project_name(current)
        
        return {
            "cwd": current,
            "project": project
        }


# グローバルインスタンス
_global_watcher: Optional[NavigationWatcher] = None


def get_watcher(logger_mini: Optional[LoggerMini] = None) -> Optional[NavigationWatcher]:
    """
    グローバルNavigationWatcherインスタンスを取得
    
    Parameters
    ----------
    logger_mini : LoggerMini, optional
        LoggerMiniインスタンス
    
    Returns
    -------
    Optional[NavigationWatcher]
        NavigationWatcherインスタンス
    """
    global _global_watcher
    
    if _global_watcher is None:
        if LoggerMini is None:
            return None
        _global_watcher = NavigationWatcher(logger_mini)
    
    if logger_mini and _global_watcher.logger_mini is None:
        _global_watcher.logger_mini = logger_mini
    
    return _global_watcher


def start_watching(logger_mini: Optional[LoggerMini] = None):
    """
    cwd監視を開始
    
    Parameters
    ----------
    logger_mini : LoggerMini, optional
        LoggerMiniインスタンス
    """
    watcher = get_watcher(logger_mini)
    if watcher:
        watcher.start()


def stop_watching():
    """cwd監視を停止"""
    global _global_watcher
    
    if _global_watcher:
        _global_watcher.stop()


def get_current_context() -> dict:
    """
    現在のコンテキスト情報を取得
    
    Returns
    -------
    dict
        コンテキスト情報
    """
    watcher = get_watcher()
    if watcher:
        return watcher.get_current_context()
    return {
        "cwd": os.getcwd(),
        "project": None
    }

