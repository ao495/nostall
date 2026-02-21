"""boot_core.py - 起動・再起動・ヘルス確認ロジック"""

import subprocess
import requests
import time
import json
import socket
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Tuple

LOG_PATH = Path(__file__).parent / "boot_log.jsonl"

MINI_SERVICES = [
    ("NanoCore", 8401, "no_stall_ai.no_stall.minis.nano_core.service:app", "/status"),
    ("MicroCore", 8402, "no_stall_ai.no_stall.minis.micro_core.service:app", "/repair?url=http://127.0.0.1:8301/health&port=8301"),
    ("StressHarnessMini", 8403, "no_stall_ai.no_stall.minis.stress_harness_mini.service:app", "/summary"),
    ("PatchMini", 8404, "no_stall_ai.no_stall.minis.patch_mini.service:app", "/statistics"),
    ("ExecutionMini", 8409, "no_stall_ai.no_stall.minis.execution_mini.service:app", "/statistics"),
]


def check_port(port: int) -> bool:
    """ポートがLISTEN中か確認"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(1)
            return s.connect_ex(("127.0.0.1", port)) == 0
    except Exception:
        return False


def check_health(port: int, health_path: str = "/") -> bool:
    """HTTPヘルスチェック"""
    try:
        url = f"http://127.0.0.1:{port}{health_path}"
        resp = requests.get(url, timeout=2)
        return resp.status_code in [200, 404]  # 404でもサービスは起動している
    except Exception:
        return False


def kill_process_on_port(port: int):
    """指定ポートでLISTENしているプロセスを停止"""
    try:
        # Windows用
        cmd = f"netstat -ano | findstr :{port}"
        out = subprocess.getoutput(cmd)
        for line in out.splitlines():
            if "LISTENING" in line:
                parts = line.split()
                if len(parts) >= 5:
                    pid = parts[-1]
                    subprocess.run(
                        ["taskkill", "/F", "/PID", pid],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )
                    time.sleep(0.5)
    except Exception:
        pass


def launch_service(name: str, port: int, path: str, health_path: str = "/") -> Dict[str, Any]:
    """サービスを起動"""
    # 既存プロセスがあれば停止
    if check_port(port):
        kill_process_on_port(port)
        time.sleep(1)
    
    # 起動コマンド実行
    cmd = ["uvicorn", path, "--host", "127.0.0.1", "--port", str(port)]
    try:
        subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
        )
        
        # 起動待機（最大10秒）
        max_wait = 10
        for _ in range(max_wait):
            time.sleep(1)
            if check_health(port, health_path):
                status = {
                    "time": datetime.now().isoformat(),
                    "mini": name,
                    "port": port,
                    "status": "up",
                    "path": path
                }
                log_status(status)
                return status
        
        # 起動失敗
        status = {
            "time": datetime.now().isoformat(),
            "mini": name,
            "port": port,
            "status": "failed",
            "path": path,
            "error": "起動タイムアウト"
        }
        log_status(status)
        return status
        
    except Exception as e:
        status = {
            "time": datetime.now().isoformat(),
            "mini": name,
            "port": port,
            "status": "failed",
            "path": path,
            "error": str(e)
        }
        log_status(status)
        return status


def log_status(status: Dict[str, Any]):
    """起動ログを記録"""
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(status, ensure_ascii=False) + "\n")


def start_all() -> List[Dict[str, Any]]:
    """全Miniを起動"""
    results = []
    for name, port, path, health_path in MINI_SERVICES:
        result = launch_service(name, port, path, health_path)
        results.append(result)
    return results


def restart_failed() -> List[Dict[str, Any]]:
    """停止しているMiniを再起動"""
    results = []
    for name, port, path, health_path in MINI_SERVICES:
        if not check_health(port, health_path):
            result = launch_service(name, port, path, health_path)
            results.append(result)
    return results


def get_status_all() -> List[Dict[str, Any]]:
    """全Miniのステータスを取得"""
    results = []
    for name, port, path, health_path in MINI_SERVICES:
        is_alive = check_health(port, health_path)
        results.append({
            "mini": name,
            "port": port,
            "status": "up" if is_alive else "down",
            "path": path
        })
    return results

