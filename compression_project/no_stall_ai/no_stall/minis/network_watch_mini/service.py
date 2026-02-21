"""
service.py
NetworkWatchMini の FastAPI サービス

既存のMiniパターンに合わせて、MiniBaseのrun()メソッドを使用して起動します。
追加のエンドポイント（/status, /recent_issues）は、MiniBaseのtask_appに追加します。
"""
import sys
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

# 相対インポートを絶対インポートに変更
try:
    from .network_watch_core import NetworkWatchMini
except ImportError:
    from no_stall.minis.network_watch_mini.network_watch_core import NetworkWatchMini

# NetworkWatchMiniインスタンスを作成（uvicorn起動用）
_mini_instance = None

def get_mini_instance():
    """NetworkWatchMiniインスタンスを取得（シングルトン）"""
    global _mini_instance
    if _mini_instance is None:
        _mini_instance = NetworkWatchMini(
            mini_id="network_watch_mini_001",
            hub_api_url="http://127.0.0.1:8100",
            commander_api_url="http://127.0.0.1:8200",
            task_port=9003,
            heartbeat_interval=10,
        )
        
        # MiniBaseのtask_appに追加エンドポイントを追加
        @_mini_instance.task_app.get("/status")
        async def status():
            """ネットワーク全体の状態を取得"""
            return _mini_instance.get_last_status()
        
        @_mini_instance.task_app.get("/recent_issues")
        async def recent_issues(limit: int = 20):
            """最近のエラーを取得"""
            return {
                "status": "ok",
                "issues": _mini_instance.get_recent_issues(limit=limit),
            }
        
        @_mini_instance.task_app.get("/auto_recovery/status")
        async def auto_recovery_status():
            """自動復旧の状態を取得"""
            result = _mini_instance.execute_task("get_auto_recovery_status", {})
            return result.get("result", {})
        
        @_mini_instance.task_app.post("/auto_recovery/enable")
        async def enable_auto_recovery():
            """自動復旧を有効化"""
            result = _mini_instance.execute_task("enable_auto_recovery", {})
            return result
        
        @_mini_instance.task_app.post("/auto_recovery/disable")
        async def disable_auto_recovery():
            """自動復旧を無効化"""
            result = _mini_instance.execute_task("disable_auto_recovery", {})
            return result
        
        @_mini_instance.task_app.post("/recovery/restart")
        async def restart_service(service_name: str):
            """
            サービスを手動で再起動
            
            Parameters
            ----------
            service_name : str
                サービス名（"hub", "commander", "messenger_mini_001", "metaprompt_mini_001", "rules_manager_mini_001"）
            """
            result = _mini_instance.execute_task("restart_service", {"service_name": service_name})
            return result
        
        # uvicorn起動時は、FastAPIのstartupイベントでHub登録とheartbeatを開始
        # MiniBase.run()を呼ぶ場合は不要（run()内で自動実行される）
    
    return _mini_instance

# uvicorn起動用のappオブジェクト
_mini = get_mini_instance()
app = _mini.task_app

# FastAPIのstartupイベントでHub登録とheartbeatを開始
@app.on_event("startup")
async def startup_event():
    """uvicorn起動時にHub登録とheartbeatを開始"""
    try:
        _mini.register_to_hub()
        _mini.start_heartbeat()
    except Exception as e:
        # エラーはログに記録するが、起動は続行
        import logging
        logging.getLogger("network_watch_mini").warning(f"Failed to register to Hub on startup: {e}")

@app.on_event("shutdown")
async def shutdown_event():
    """uvicorn終了時の処理"""
    try:
        _mini.stop_heartbeat()
    except Exception:
        pass


def main():
    """NetworkWatchMiniを起動（直接実行時）"""
    mini = get_mini_instance()
    # MiniBaseのrun()メソッドを呼び出し（Hub登録、タスクサーバー起動、メインループ）
    mini.run()


if __name__ == "__main__":
    main()

