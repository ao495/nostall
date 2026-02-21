"""
service.py
AutoHeal Mini Service - FastAPI サーバー

完全自律修復システムのAPIを提供する。
"""
from __future__ import annotations

import sys
import logging
import threading
import time
from pathlib import Path
from typing import Dict, Any, Optional

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI
from pydantic import BaseModel

# AutoHealCoreのインポート
try:
    from .heal_core import AutoHealCore
except ImportError:
    try:
        from no_stall_ai.no_stall.minis.auto_heal_mini.heal_core import AutoHealCore
    except ImportError:
        from minis.auto_heal_mini.heal_core import AutoHealCore

app = FastAPI(
    title="AutoHeal Mini Service",
    version="1.0.0",
    description="NoStall AutoHeal - 完全自律修復システム"
)

# AutoHealCore インスタンス（シングルトン）
_core: Optional[AutoHealCore] = None
_heal_thread: Optional[threading.Thread] = None
_heal_enabled = False

# ロガー設定
logger = logging.getLogger("auto_heal_mini")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)


def get_core() -> AutoHealCore:
    """AutoHealCoreインスタンスを取得"""
    global _core
    if _core is None:
        _core = AutoHealCore()
        logger.info("[AutoHealMini] AutoHealCore instance created")
    return _core


def heal_loop():
    """バックグラウンドで治癒ループを実行"""
    global _heal_enabled
    core = get_core()
    
    logger.info("[AutoHealMini] Heal loop started")
    
    while _heal_enabled:
        try:
            results = core.heal_cycle()
            
            if results:
                for result in results:
                    mini_id = result.get("mini_id")
                    action = result.get("action")
                    success = result.get("result", {}).get("success", False)
                    
                    logger.info(
                        f"[AutoHealMini] Recovery executed: "
                        f"mini={mini_id}, action={action}, success={success}"
                    )
            
            # 30秒間隔でチェック
            time.sleep(30)
            
        except Exception as e:
            logger.error(f"[AutoHealMini] Error in heal loop: {e}")
            time.sleep(30)


@app.get("/health")
def health() -> Dict[str, Any]:
    """ヘルスチェック"""
    return {
        "status": "ok",
        "service": "AutoHealMini",
        "version": "1.0.0",
        "heal_enabled": _heal_enabled,
    }


@app.post("/heal/start")
def start_heal() -> Dict[str, Any]:
    """治癒ループを開始"""
    global _heal_enabled, _heal_thread
    
    if _heal_enabled:
        return {
            "status": "already_running",
            "message": "Heal loop is already running"
        }
    
    _heal_enabled = True
    
    _heal_thread = threading.Thread(
        target=heal_loop,
        daemon=True,
        name="AutoHealLoop"
    )
    _heal_thread.start()
    
    logger.info("[AutoHealMini] Heal loop started")
    
    return {
        "status": "ok",
        "message": "Heal loop started"
    }


@app.post("/heal/stop")
def stop_heal() -> Dict[str, Any]:
    """治癒ループを停止"""
    global _heal_enabled
    
    _heal_enabled = False
    
    logger.info("[AutoHealMini] Heal loop stopped")
    
    return {
        "status": "ok",
        "message": "Heal loop stopped"
    }


@app.post("/heal/cycle")
def run_single_cycle() -> Dict[str, Any]:
    """1回の治癒サイクルを手動実行"""
    core = get_core()
    results = core.heal_cycle()
    
    return {
        "status": "ok",
        "results": results,
        "count": len(results)
    }


@app.get("/heal/status")
def get_status() -> Dict[str, Any]:
    """現在の状態を取得"""
    return {
        "status": "ok",
        "heal_enabled": _heal_enabled,
        "thread_alive": _heal_thread.is_alive() if _heal_thread else False,
    }


@app.on_event("startup")
async def startup():
    """起動時の処理"""
    logger.info("[AutoHealMini] AutoHeal Mini Service starting")
    
    # 起動時に自動で治癒ループを開始
    global _heal_enabled, _heal_thread
    _heal_enabled = True
    
    _heal_thread = threading.Thread(
        target=heal_loop,
        daemon=True,
        name="AutoHealLoop"
    )
    _heal_thread.start()
    
    logger.info("[AutoHealMini] Heal loop auto-started")


@app.on_event("shutdown")
async def shutdown():
    """停止時の処理"""
    global _heal_enabled
    _heal_enabled = False
    logger.info("[AutoHealMini] AutoHeal Mini Service stopping")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8340)



