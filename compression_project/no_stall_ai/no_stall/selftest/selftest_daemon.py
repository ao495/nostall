"""
selftest_daemon.py
SelfTest Daemon - 常駐監視ループ

NoStallクラスタを定期的に監視し、問題があれば自動復旧・通知を行う
"""
import sys
import os
import time
import json
import logging
import signal
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[4]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from no_stall_ai.no_stall.selftest.test_executor import TestExecutor
from no_stall_ai.no_stall.selftest.recovery_actions import RecoveryActions
from no_stall_ai.no_stall.selftest.webhook_notifier import WebhookNotifier

# ====== 設定 ======
DEFAULT_CONFIG = {
    "interval_sec": 60,
    "webhook_url": None,
    "webhook_enabled": False,
    "auto_recover": True,
    "heartbeat_check": True,
    "heartbeat_timeout_sec": 60,
    "log_file": "logs/selftest_daemon.log"
}

CONFIG_FILE = BASE / "no_stall_ai" / "no_stall" / "configs" / "selftest_config.json"

# ====== Logger設定 ======
def setup_logger(log_file: str):
    """Loggerを設定"""
    log_dir = Path(log_file).parent
    log_dir.mkdir(parents=True, exist_ok=True)
    
    logger = logging.getLogger("selftest_daemon")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    
    # ファイルハンドラ
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.INFO)
    file_formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)
    
    # コンソールハンドラ
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(file_formatter)
    logger.addHandler(console_handler)
    
    return logger

logger = setup_logger(DEFAULT_CONFIG["log_file"])

# ====== グローバル変数 ======
running = True
test_executor = None
recovery_actions = None
webhook_notifier = None
config = DEFAULT_CONFIG.copy()

# ====== シグナルハンドラ ======
def signal_handler(signum, frame):
    """シグナルハンドラ（Ctrl+C等で終了）"""
    global running
    logger.info("[SelfTestDaemon] Received shutdown signal, stopping...")
    running = False

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

# ====== 設定読み込み ======
def load_config() -> Dict[str, Any]:
    """設定ファイルを読み込む"""
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                file_config = json.load(f)
                merged_config = DEFAULT_CONFIG.copy()
                merged_config.update(file_config)
                return merged_config
        except Exception as e:
            logger.warning(f"[SelfTestDaemon] Failed to load config file: {e}, using defaults")
    return DEFAULT_CONFIG.copy()

# ====== Heartbeatチェック ======
async def check_heartbeats(test_executor: TestExecutor, timeout_sec: int) -> Dict[str, Any]:
    """
    Mini群のHeartbeatをチェック
    
    Parameters
    ----------
    test_executor : TestExecutor
        テスト実行エンジン
    timeout_sec : int
        タイムアウト秒数
        
    Returns
    -------
    Dict[str, Any]
        Heartbeatチェック結果
    """
    result = {
        "stale_minis": [],
        "healthy_minis": [],
        "total": 0
    }
    
    try:
        minis = await test_executor.get_minis_list()
        result["total"] = len(minis)
        
        current_time = time.time()
        
        for mini in minis:
            mini_id = mini.get("mini_id", "unknown")
            # Hubからlast_heartbeatを取得（実際の実装ではHub APIから取得）
            # ここでは簡易的に、Miniのhealth checkで代替
            try:
                host = mini.get("host", "127.0.0.1")
                port = mini.get("port", 0)
                if port == 0:
                    continue
                
                import httpx
                async with httpx.AsyncClient(timeout=5.0) as client:
                    health_url = f"http://{host}:{port}/health"
                    resp = await client.get(health_url)
                    if resp.status_code == 200:
                        result["healthy_minis"].append(mini_id)
                    else:
                        result["stale_minis"].append(mini_id)
            except Exception:
                result["stale_minis"].append(mini_id)
        
    except Exception as e:
        logger.error(f"[SelfTestDaemon] Heartbeat check failed: {e}")
    
    return result

# ====== メインループ ======
async def daemon_loop():
    """デーモンループ本体"""
    global running, test_executor, recovery_actions, webhook_notifier, config
    
    logger.info("=" * 60)
    logger.info("[SelfTestDaemon] Starting watchdog loop...")
    logger.info(f"[SelfTestDaemon] Interval: {config['interval_sec']} seconds")
    logger.info(f"[SelfTestDaemon] Auto-recover: {config['auto_recover']}")
    logger.info(f"[SelfTestDaemon] Webhook enabled: {config['webhook_enabled']}")
    logger.info(f"[SelfTestDaemon] Heartbeat check: {config['heartbeat_check']}")
    logger.info("=" * 60)
    
    # インスタンス初期化
    commander_url = os.getenv("COMMANDER_URL", "http://127.0.0.1:8200")
    hub_url = os.getenv("HUB_URL", "http://127.0.0.1:8100")
    
    test_executor = TestExecutor(commander_url=commander_url, hub_url=hub_url)
    recovery_actions = RecoveryActions(hub_url=hub_url)
    webhook_notifier = WebhookNotifier()
    
    consecutive_errors = 0
    max_consecutive_errors = 5
    
    while running:
        try:
            # テスト実行
            logger.info("[SelfTestDaemon] Running full test...")
            test_result = await test_executor.run_all_tests()
            
            # Heartbeatチェック（有効な場合）
            if config.get("heartbeat_check", True):
                heartbeat_result = await check_heartbeats(
                    test_executor,
                    config.get("heartbeat_timeout_sec", 60)
                )
                test_result["heartbeat"] = heartbeat_result
                
                if heartbeat_result.get("stale_minis"):
                    stale_count = len(heartbeat_result["stale_minis"])
                    test_result["warnings"].append(f"{stale_count} Mini(s) have stale heartbeats")
                    if test_result["status"] == "ok":
                        test_result["status"] = "warning"
            
            # ステータスログ
            status_emoji = {
                "ok": "✅",
                "warning": "⚠️",
                "error": "❌"
            }.get(test_result.get("status", "unknown"), "❓")
            
            logger.info(
                f"[SelfTest] {status_emoji} Status: {test_result.get('status', 'unknown')} | "
                f"Commander: {test_result.get('commander', 'unknown')} | "
                f"Hub: {test_result.get('hub', 'unknown')} | "
                f"Clarify: {test_result.get('clarify', {}).get('ok', 0)}/{test_result.get('clarify', {}).get('ok', 0) + test_result.get('clarify', {}).get('fail', 0)} | "
                f"Commit: {test_result.get('commit', {}).get('ok', 0)}/{test_result.get('commit', {}).get('ok', 0) + test_result.get('commit', {}).get('fail', 0)}"
            )
            
            if test_result.get("drift_score") is not None:
                logger.info(f"[SelfTest] Context drift score: {test_result['drift_score']:.3f}")
            
            # エラー検出時の自動復旧
            if test_result.get("status") == "error" and config.get("auto_recover", True):
                logger.warning("[SelfTestDaemon] Error detected → Running auto recovery")
                try:
                    recovery_result = await recovery_actions.auto_recover(test_result)
                    if recovery_result.get("success"):
                        logger.info(f"[SelfTestDaemon] Recovery successful: {recovery_result.get('actions_taken', [])}")
                    else:
                        logger.warning(f"[SelfTestDaemon] Recovery failed: {recovery_result.get('errors', [])}")
                except Exception as e:
                    logger.error(f"[SelfTestDaemon] Recovery error: {e}")
            
            # Webhook通知（有効な場合）
            if config.get("webhook_enabled", False) and config.get("webhook_url"):
                try:
                    await webhook_notifier.send(test_result, config["webhook_url"])
                    logger.info("[SelfTestDaemon] Webhook notification sent")
                except Exception as e:
                    logger.warning(f"[SelfTestDaemon] Webhook notification failed: {e}")
            
            # 警告がある場合はログに記録
            if test_result.get("warnings"):
                for warning in test_result["warnings"]:
                    logger.warning(f"[SelfTest] Warning: {warning}")
            
            # エラーがある場合はログに記録
            if test_result.get("errors"):
                for error in test_result["errors"]:
                    logger.error(f"[SelfTest] Error: {error}")
            
            consecutive_errors = 0  # リセット
            
            # 待機
            logger.info(f"[SelfTestDaemon] Waiting {config['interval_sec']} seconds until next check...")
            await asyncio.sleep(config["interval_sec"])
            
        except KeyboardInterrupt:
            logger.info("[SelfTestDaemon] Received interrupt signal")
            running = False
            break
        except Exception as e:
            consecutive_errors += 1
            logger.error(f"[SelfTestDaemon] Unexpected error: {e}", exc_info=True)
            
            if consecutive_errors >= max_consecutive_errors:
                logger.critical(f"[SelfTestDaemon] Too many consecutive errors ({consecutive_errors}), stopping daemon")
                running = False
                break
            
            # エラー時は短い間隔でリトライ
            await asyncio.sleep(10)
    
    logger.info("[SelfTestDaemon] Daemon loop stopped")

# ====== メインエントリーポイント ======
def main():
    """メイン関数"""
    global config
    
    # 設定読み込み
    config = load_config()
    
    # Logger再設定（設定ファイルのlog_fileを使用）
    if config.get("log_file") != DEFAULT_CONFIG["log_file"]:
        global logger
        logger = setup_logger(config["log_file"])
    
    # 環境変数で上書き可能
    if os.getenv("SELFTEST_INTERVAL"):
        try:
            config["interval_sec"] = int(os.getenv("SELFTEST_INTERVAL"))
        except ValueError:
            pass
    
    if os.getenv("WEBHOOK_URL"):
        config["webhook_url"] = os.getenv("WEBHOOK_URL")
        config["webhook_enabled"] = True
    
    # 非同期ループ実行
    import asyncio
    try:
        asyncio.run(daemon_loop())
    except KeyboardInterrupt:
        logger.info("[SelfTestDaemon] Shutting down...")
    except Exception as e:
        logger.critical(f"[SelfTestDaemon] Fatal error: {e}", exc_info=True)
        sys.exit(1)

if __name__ == "__main__":
    main()














