"""
mini_lifecycle.py
Mini Lifecycle Manager - セルフヒーリング機能付きMiniライフサイクル管理

STEP3-A2-3: フルセルフヒーリング構造
"""

import time
import subprocess
import requests
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional, Callable

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))


class MiniLifecycleManager:
    """
    Miniのライフサイクル管理＋自己修復
    
    3段階のセルフヒーリング:
    1. リトライ＆再起動
    2. 再生成（テンプレから作り直し）
    3. フェイルマーク＋代替案（fallback Mini）
    """
    
    def __init__(self, logger, max_retries: int = 3, health_timeout: float = 5.0):
        """
        Parameters
        ----------
        logger
            ロガーインスタンス
        max_retries : int
            最大リトライ回数（デフォルト: 3）
        health_timeout : float
            ヘルスチェックタイムアウト（秒、デフォルト: 5.0）
        """
        self.logger = logger
        self.max_retries = max_retries
        self.health_timeout = health_timeout
        self.processes: Dict[str, subprocess.Popen] = {}  # mini_id -> Popen
    
    def start_mini(self, mini_profile: Dict[str, Any]) -> Optional[subprocess.Popen]:
        """
        Miniを起動
        
        Parameters
        ----------
        mini_profile : Dict[str, Any]
            Miniプロファイル
            {
                "mini_id": str,
                "module": str,  # "no_stall.mini_services.navigation_optimizer_..."
                "host": str,    # デフォルト: "127.0.0.1"
                "port": int
            }
        
        Returns
        -------
        Optional[subprocess.Popen]
            起動したプロセス、失敗時はNone
        """
        mini_id = mini_profile["mini_id"]
        module = mini_profile["module"]
        host = mini_profile.get("host", "127.0.0.1")
        port = mini_profile["port"]
        
        cmd = [
            sys.executable, "-m", "uvicorn",
            f"{module}:app",
            "--host", host,
            "--port", str(port)
        ]
        
        self.logger.info(f"[SelfHeal] Starting mini {mini_id} on {host}:{port}")
        
        try:
            # Windowsの場合、新しいコンソールウィンドウで起動
            creation_flags = 0
            if sys.platform == "win32":
                creation_flags = subprocess.CREATE_NEW_CONSOLE
            
            proc = subprocess.Popen(
                cmd,
                cwd=str(BASE),
                creationflags=creation_flags
            )
            
            self.processes[mini_id] = proc
            return proc
            
        except Exception as e:
            self.logger.error(f"[SelfHeal] Failed to start mini {mini_id}: {e}")
            return None
    
    def stop_mini(self, mini_id: str) -> bool:
        """
        Miniを停止
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        
        Returns
        -------
        bool
            成功した場合True
        """
        proc = self.processes.get(mini_id)
        if proc and proc.poll() is None:
            self.logger.info(f"[SelfHeal] Stopping mini {mini_id}")
            try:
                if sys.platform == "win32":
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                else:
                    proc.send_signal(subprocess.signal.SIGTERM)
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                
                if mini_id in self.processes:
                    del self.processes[mini_id]
                return True
            except Exception as e:
                self.logger.error(f"[SelfHeal] Failed to stop mini {mini_id}: {e}")
                return False
        return False
    
    def check_health(self, mini_profile: Dict[str, Any]) -> bool:
        """
        Miniのヘルスチェック
        
        Parameters
        ----------
        mini_profile : Dict[str, Any]
            Miniプロファイル
        
        Returns
        -------
        bool
            ヘルシーな場合True
        """
        host = mini_profile.get("host", "127.0.0.1")
        port = mini_profile["port"]
        url = f"http://{host}:{port}/health"
        
        try:
            resp = requests.get(url, timeout=self.health_timeout)
            if resp.status_code == 200:
                data = resp.json()
                return data.get("status") == "ok"
        except Exception as e:
            self.logger.debug(f"[SelfHeal] Health check failed for {mini_profile.get('mini_id')}: {e}")
            return False
        
        return False
    
    def ensure_healthy(
        self,
        mini_profile: Dict[str, Any],
        regenerate_fn: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Miniがヘルシーになるまでセルフヒーリングを実行
        
        Parameters
        ----------
        mini_profile : Dict[str, Any]
            Miniプロファイル
        regenerate_fn : Optional[Callable]
            再生成用コールバック（mini_profileを受け取り、新しいprofileを返す）
        
        Returns
        -------
        Optional[Dict[str, Any]]
            ヘルシーなMiniプロファイル、失敗時はNone
        """
        mini_id = mini_profile["mini_id"]
        last_error = None
        
        # ステージ1: リトライ＆再起動
        for attempt in range(1, self.max_retries + 1):
            self.logger.info(f"[SelfHeal] Try #{attempt}/{self.max_retries} for {mini_id}")
            
            # 既存のプロセスがあれば停止
            self.stop_mini(mini_id)
            
            # Miniを起動
            proc = self.start_mini(mini_profile)
            if not proc:
                last_error = f"Failed to start process on attempt {attempt}"
                continue
            
            # 起動待ち
            time.sleep(1.5)
            
            # ヘルスチェック
            if self.check_health(mini_profile):
                self.logger.info(f"[SelfHeal] Mini {mini_id} is healthy after {attempt} attempt(s)")
                self._log_event("mini_self_heal_success", mini_profile, attempt)
                return mini_profile
            
            # ダメなら停止して次の手へ
            self.stop_mini(mini_id)
            last_error = f"Health check failed on attempt {attempt}"
        
        # ステージ2: 全リトライ失敗 → 再生成フェーズ
        self.logger.warning(f"[SelfHeal] Mini {mini_id} failed all retries, attempting regeneration")
        
        if regenerate_fn is not None:
            try:
                self.logger.info(f"[SelfHeal] Regenerating mini {mini_id}")
                new_profile = regenerate_fn(mini_profile)
                
                if not new_profile:
                    self.logger.error(f"[SelfHeal] Regeneration failed for {mini_id}")
                    self._log_event("mini_regeneration_failed", mini_profile, None)
                    return None
                
                self._log_event("mini_regenerated", new_profile, None)
                
                # 再生成したMiniでもう一度だけ試す
                new_mini_id = new_profile["mini_id"]
                proc = self.start_mini(new_profile)
                if proc:
                    time.sleep(1.5)
                    if self.check_health(new_profile):
                        self.logger.info(f"[SelfHeal] Regenerated mini is healthy: {new_mini_id}")
                        self._log_event("mini_self_heal_success_regenerated", new_profile, None)
                        return new_profile
                    
                    self.stop_mini(new_mini_id)
                
            except Exception as e:
                self.logger.error(f"[SelfHeal] Regeneration error: {e}")
        
        # ステージ3: それでもダメ → disable + fallback
        self.logger.error(f"[SelfHeal] Mini {mini_id} marked as failed (all recovery attempts exhausted)")
        self._log_event("mini_mark_failed", mini_profile, None)
        return None
    
    def _log_event(self, event_type: str, mini_profile: Dict[str, Any], attempt: Optional[int]):
        """
        イベントをログに記録
        
        Parameters
        ----------
        event_type : str
            イベントタイプ
        mini_profile : Dict[str, Any]
            Miniプロファイル
        attempt : Optional[int]
            試行回数
        """
        mini_id = mini_profile.get("mini_id", "unknown")
        ts = datetime.now(timezone.utc).isoformat()
        
        self.logger.info(
            f"[SelfHeal][{event_type}] mini={mini_id} attempt={attempt} ts={ts}"
        )
        
        # LoggerMiniにも記録（可能な場合）
        try:
            from no_stall_ai.no_stall.mini_services.logger_mini import LoggerMini, LoggerConfig
            base_dir = Path(__file__).resolve().parents[2]
            logger_mini = LoggerMini(LoggerConfig(base_dir=base_dir))
            logger_mini.log_event(
                event_type=event_type,
                category="action",
                payload={
                    "mini_id": mini_id,
                    "attempt": attempt,
                    "mini_type": mini_profile.get("mini_type", "unknown"),
                    "port": mini_profile.get("port")
                },
                source="mini_lifecycle"
            )
        except Exception:
            pass  # LoggerMiniが利用できない場合はスキップ











