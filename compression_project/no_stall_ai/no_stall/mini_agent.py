"""
mini_agent.py
NoStall Mini Agent - Hub API連動型軽量ノード

Hub APIと正式に連動する「Miniノード（軽量NoStall Mini）」の基本形。
起動時にHubに登録し、定期的に心拍を送信して状態を報告します。
"""

import requests
import psutil
import time
import uuid
import signal
import sys
import threading
import socket
from pathlib import Path
from datetime import datetime
from typing import Optional
from fastapi import FastAPI
from pydantic import BaseModel
import uvicorn

# ====== CONFIG ======
HUB_API_URL = "http://127.0.0.1:8100"  # Hub APIのURL
HEARTBEAT_INTERVAL = 5  # 心拍送信間隔（秒）
LOG_DIR = Path(__file__).parent / "mini_logs"
TASK_PORT_START = 9000  # タスクAPI用ポートの開始番号

# ====== Global State ======
mini_id: Optional[str] = None
running = True
log_file: Optional[Path] = None
task_port: Optional[int] = None
task_app = FastAPI(title=f"Mini Task API")


def generate_mini_id() -> str:
    """ランダムなmini_idを生成"""
    random_suffix = str(uuid.uuid4())[:8]
    return f"mini_{random_suffix}"


def log_message(message: str, level: str = "INFO"):
    """ログをコンソールとファイルに出力"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_line = f"[{timestamp}] [{level}] {message}"
    
    # コンソール出力
    print(log_line)
    
    # ファイル出力
    if log_file:
        try:
            with log_file.open("a", encoding="utf-8") as f:
                f.write(log_line + "\n")
        except Exception as e:
            print(f"[ERROR] Failed to write log: {e}")


def find_free_port(start_port: int = TASK_PORT_START) -> int:
    """利用可能なポートを見つける"""
    for port in range(start_port, start_port + 100):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(('127.0.0.1', port))
                return port
            except OSError:
                continue
    raise RuntimeError("Could not find free port")


def register_to_hub() -> bool:
    """HubにMiniを登録"""
    global mini_id, task_port
    
    try:
        mini_id = generate_mini_id()
        task_port = find_free_port()
        log_message(f"Registering to Hub as '{mini_id}' (task_port={task_port})...")
        
        register_url = f"{HUB_API_URL}/api/minis/register"
        payload = {
            "mini_id": mini_id,
            "host": "127.0.0.1",  # 実際の環境に応じて変更
            "port": task_port,  # タスクAPI用ポート
            "capabilities": ["heartbeat", "monitor", "task"]
        }
        
        response = requests.post(register_url, json=payload, timeout=5)
        response.raise_for_status()
        
        result = response.json()
        if result.get("status") == "ok":
            log_message(f"Successfully registered to Hub: {mini_id}")
            return True
        else:
            log_message(f"Registration failed: {result.get('msg', 'Unknown error')}", "ERROR")
            return False
            
    except requests.exceptions.RequestException as e:
        log_message(f"Failed to connect to Hub: {e}", "ERROR")
        return False
    except Exception as e:
        log_message(f"Registration error: {e}", "ERROR")
        return False


def get_system_metrics() -> dict:
    """システムメトリクスを取得（CPU、メモリ）"""
    try:
        cpu_percent = psutil.cpu_percent(interval=0.1)
        memory = psutil.virtual_memory()
        return {
            "cpu": round(cpu_percent, 2),
            "memory": round(memory.percent, 2),
            "memory_used_mb": round(memory.used / (1024 * 1024), 2),
            "memory_total_mb": round(memory.total / (1024 * 1024), 2)
        }
    except Exception as e:
        log_message(f"Failed to get system metrics: {e}", "WARNING")
        return {
            "cpu": 0.0,
            "memory": 0.0,
            "memory_used_mb": 0.0,
            "memory_total_mb": 0.0
        }


def send_heartbeat(status: str = "active") -> bool:
    """Hubに心拍を送信"""
    if not mini_id:
        log_message("Cannot send heartbeat: mini_id not set", "ERROR")
        return False
    
    try:
        heartbeat_url = f"{HUB_API_URL}/api/minis/heartbeat"
        metrics = get_system_metrics()
        
        payload = {
            "mini_id": mini_id,
            "status": status,
            "data": {
                "timestamp": datetime.now().isoformat(),
                **metrics
            }
        }
        
        response = requests.post(heartbeat_url, json=payload, timeout=2)
        response.raise_for_status()
        
        result = response.json()
        if result.get("status") == "ok":
            log_message(f"Heartbeat sent: status={status}, cpu={metrics['cpu']}%, memory={metrics['memory']}%")
            return True
        else:
            log_message(f"Heartbeat failed: {result.get('msg', 'Unknown error')}", "WARNING")
            return False
            
    except requests.exceptions.RequestException as e:
        log_message(f"Failed to send heartbeat: {e}", "WARNING")
        return False
    except Exception as e:
        log_message(f"Heartbeat error: {e}", "ERROR")
        return False


def send_shutdown_signal():
    """停止時にHubにshutdownステータスを送信"""
    if not mini_id:
        return
    
    log_message("Sending shutdown signal to Hub...")
    try:
        send_heartbeat(status="shutdown")
        log_message("Shutdown signal sent successfully")
    except Exception as e:
        log_message(f"Failed to send shutdown signal: {e}", "ERROR")


def signal_handler(signum, frame):
    """シグナルハンドラ（Ctrl+Cなど）"""
    global running
    log_message(f"Received signal {signum}, shutting down...")
    running = False


def execute_task(task: str, params: dict) -> dict:
    """タスクを実行する疑似処理"""
    if task == "echo":
        return params
    elif task == "sum":
        a = params.get("a", 0)
        b = params.get("b", 0)
        return {"result": a + b}
    else:
        return {"info": "task received", "task": task}


# ====== FastAPI Task Endpoints ======
class TaskRequest(BaseModel):
    task: str
    params: dict = {}


@task_app.post("/task/execute")
async def task_execute(req: TaskRequest):
    """タスク実行エンドポイント"""
    log_message(f"Task received: {req.task} with params={req.params}")
    
    try:
        result = execute_task(req.task, req.params)
        log_message(f"Task '{req.task}' executed successfully: {result}")
        return {"status": "ok", "result": result}
    except Exception as e:
        log_message(f"Task execution error: {e}", "ERROR")
        return {"status": "error", "msg": str(e)}


def run_task_server():
    """タスクAPIサーバーをバックグラウンドで起動"""
    global task_port
    if not task_port:
        return
    
    try:
        log_message(f"Starting task API server on port {task_port}...")
        config = uvicorn.Config(
            app=task_app,
            host="127.0.0.1",
            port=task_port,
            log_level="warning"  # uvicornのログを抑制
        )
        server = uvicorn.Server(config)
        server.run()
    except Exception as e:
        log_message(f"Task server error: {e}", "ERROR")


def heartbeat_loop():
    """心拍ループ（メインループ）"""
    log_message("Starting heartbeat loop...")
    consecutive_failures = 0
    max_failures = 3
    
    while running:
        try:
            success = send_heartbeat(status="active")
            
            if success:
                consecutive_failures = 0
            else:
                consecutive_failures += 1
                if consecutive_failures >= max_failures:
                    log_message(f"Heartbeat failed {consecutive_failures} times, stopping...", "ERROR")
                    break
            
            # 次の心拍まで待機
            for _ in range(HEARTBEAT_INTERVAL):
                if not running:
                    break
                time.sleep(1)
                
        except KeyboardInterrupt:
            log_message("Keyboard interrupt received")
            break
        except Exception as e:
            log_message(f"Unexpected error in heartbeat loop: {e}", "ERROR")
            consecutive_failures += 1
            if consecutive_failures >= max_failures:
                break
            time.sleep(1)


def main():
    """メイン関数"""
    global log_file
    
    # ログディレクトリを作成
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    
    # シグナルハンドラを設定
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    log_message("=" * 60)
    log_message("NoStall Mini Agent Starting...")
    log_message(f"Hub API URL: {HUB_API_URL}")
    log_message(f"Heartbeat Interval: {HEARTBEAT_INTERVAL} seconds")
    log_message("=" * 60)
    
    # Hubに登録
    if not register_to_hub():
        log_message("Failed to register to Hub. Exiting.", "ERROR")
        sys.exit(1)
    
    # ログファイルを設定
    if mini_id:
        log_file = LOG_DIR / f"{mini_id}.log"
        log_message(f"Log file: {log_file}")
    
    # タスクAPIサーバーをバックグラウンドスレッドで起動
    task_server_thread = threading.Thread(target=run_task_server, daemon=True)
    task_server_thread.start()
    log_message(f"Task API server started in background thread (port={task_port})")
    
    # サーバー起動を少し待つ
    time.sleep(1)
    
    try:
        # 心拍ループを開始
        heartbeat_loop()
    except Exception as e:
        log_message(f"Fatal error: {e}", "ERROR")
    finally:
        # 停止処理
        log_message("Shutting down...")
        send_shutdown_signal()
        log_message("Mini Agent stopped")
        log_message("=" * 60)


if __name__ == "__main__":
    main()

