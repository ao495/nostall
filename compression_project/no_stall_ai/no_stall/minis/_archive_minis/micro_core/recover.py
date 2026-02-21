"""recover.py - 再試行・再起動制御"""

import subprocess
import time
import json
import requests
import socket
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

LOG_PATH = Path(__file__).parent / "micro_log.jsonl"
REPAIR_LOG_PATH = Path(__file__).parent.parent.parent.parent.parent / "logs" / "micro_repair.jsonl"

COMMANDER_URL = "http://127.0.0.1:8200"
QA_MINI_URL = "http://127.0.0.1:8406"

# Mini名からモジュールパスへのマッピング
MINI_MODULE_MAP = {
    "NanoCore": "no_stall_ai.no_stall.minis.nano_core.service:app",
    "MicroCore": "no_stall_ai.no_stall.minis.micro_core.service:app",
    "StressHarnessMini": "no_stall_ai.no_stall.minis.stress_harness_mini.service:app",
    "PatchMini": "no_stall_ai.no_stall.minis.patch_mini.service:app",
    "BootFlowMini": "no_stall_ai.no_stall.minis.boot_flow_mini.service:app",
    "QAMini": "no_stall_ai.no_stall.minis.qa_mini.service:app",
    "GuardMini": "no_stall_ai.no_stall.minis.guard_mini.service:app",
    "MetaAuditMini": "no_stall_ai.no_stall.minis.meta_audit_mini.service:app",
    "ExecutionMini": "no_stall_ai.no_stall.minis.execution_mini.service:app",
    "VerifierMini": "no_stall_ai.no_stall.minis.verifier_mini.service:app",
    "ReflectMini": "no_stall_ai.no_stall.minis.reflect_mini.service:app",
    "ClarifyMini": "no_stall_ai.no_stall.minis.clarify_mini.service:app",
    "FluxMini": "no_stall_ai.no_stall.minis.flux_mini.service:app",
}


def kill_process_on_port(port: int) -> bool:
    """指定ポートでLISTENしているプロセスを確実に停止"""
    try:
        # ポートが使用中か確認
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(1)
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return True  # 既にポートが空いている
        
        # netstatでPIDを取得
        cmd = f"netstat -ano | findstr :{port}"
        out = subprocess.getoutput(cmd)
        pids = []
        
        for line in out.splitlines():
            if "LISTENING" in line:
                parts = line.split()
                if len(parts) >= 5:
                    pid = parts[-1]
                    if pid.isdigit():
                        pids.append(pid)
        
        # 各PIDを停止
        killed = False
        for pid in pids:
            try:
                subprocess.run(
                    ["taskkill", "/F", "/PID", pid],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5
                )
                killed = True
            except Exception:
                pass
        
        # 停止確認（最大3秒待機）
        for _ in range(3):
            time.sleep(1)
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(1)
                if s.connect_ex(("127.0.0.1", port)) != 0:
                    return True  # ポートが空いた
        
        return killed
    except Exception:
        return False


def restart_service(port: int, mini_name: str = None, url: str = None) -> Dict[str, Any]:
    """
    指定ポートのMiniを再起動
    
    Parameters
    ----------
    port : int
        ポート番号
    mini_name : str
        Mini名（オプション）
    url : str
        ヘルスチェックURL（オプション）
    
    Returns
    -------
    Dict[str, Any]
        修復結果
    """
    start_time = datetime.now()
    
    # プロセス停止
    killed = kill_process_on_port(port)
    time.sleep(1)
    
    # モジュールパスを取得
    module_path = None
    if mini_name and mini_name in MINI_MODULE_MAP:
        module_path = MINI_MODULE_MAP[mini_name]
    else:
        # デフォルトの推測（ポートベース）
        module_path = f"no_stall_ai.no_stall.minis.unknown.service:app"
    
    # 再起動コマンド実行
    restart_cmd = ["uvicorn", module_path, "--host", "127.0.0.1", "--port", str(port)]
    try:
        subprocess.Popen(
            restart_cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
        )
    except Exception as e:
        record = {
            "mini": mini_name or "unknown",
            "port": port,
            "action": "restart_failed",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }
        log_repair(record)
        return record
    
    # 起動確認（最大10秒待機）
    started = False
    for _ in range(10):
        time.sleep(1)
        if url:
            try:
                resp = requests.get(url, timeout=2)
                if resp.status_code == 200:
                    started = True
                    break
            except Exception:
                pass
        else:
            # URLがない場合はポートチェック
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(1)
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    started = True
                    break
    
    elapsed = (datetime.now() - start_time).total_seconds()
    
    record = {
        "mini": mini_name or "unknown",
        "port": port,
        "action": "restart",
        "killed": killed,
        "started": started,
        "elapsed_seconds": round(elapsed, 2),
        "timestamp": datetime.now().isoformat()
    }
    
    log_repair(record)
    
    # CommanderとQAMiniに報告
    try:
        requests.post(
            f"{COMMANDER_URL}/commander/log/repair",
            json=record,
            timeout=3
        )
    except Exception:
        pass
    
    try:
        requests.post(
            f"{QA_MINI_URL}/qa/report",
            json={"repair_event": record},
            timeout=3
        )
    except Exception:
        pass
    
    return record


def retry_request(url: str, max_retry: int = 3) -> bool:
    """HTTP再試行"""
    for i in range(max_retry):
        try:
            res = requests.get(url, timeout=3)
            if res.status_code == 200:
                return True
        except Exception:
            if i < max_retry - 1:
                time.sleep(1)
    return False


def log_repair(record: Dict[str, Any]):
    """修復ログを記録"""
    # 既存ログ
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    
    # 詳細修復ログ
    REPAIR_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(REPAIR_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

