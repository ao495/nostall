# no_stall_ai/no_stall/mini_services/test_runner_mini.py
"""
Test Runner Mini
クラスタの各サービスをテストする「QA係」Miniサービス
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Dict, Any, List
from datetime import datetime

import requests
from fastapi import FastAPI

BASE_DIR = Path(__file__).resolve().parents[3]  # compression_project ルート想定
NOSTALL_DIR = BASE_DIR / ".nostall"
TEST_RUNNER_DIR = NOSTALL_DIR / "test_runner"
TEST_RUNNER_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="NoStall Test Runner Mini", version="0.1.0")

# テスト対象サービス
TARGETS = {
    "hub": "http://127.0.0.1:8100/health",
    "commander": "http://127.0.0.1:8200/health",
    "log_curator": "http://127.0.0.1:8306/health",
    "health": "http://127.0.0.1:8307/health",
    "projectmap": "http://127.0.0.1:8302/health",
}


@app.get("/health")
def health():
    """Test Runner Mini自身のヘルスチェック"""
    return {
        "status": "ok",
        "service": "test_runner_mini"
    }


@app.get("/run_tests")
def run_tests():
    """各サービスのヘルスチェックを実行して結果を返す"""
    results: Dict[str, Dict[str, Any]] = {}
    overall_ok = True
    
    for name, url in TARGETS.items():
        t0 = time.time()
        ok = False
        status_code = None
        error_msg = None
        
        try:
            res = requests.get(url, timeout=2)
            status_code = res.status_code
            ok = res.status_code == 200
            if ok:
                try:
                    data = res.json()
                    if isinstance(data, dict) and data.get("status") not in (None, "ok", "healthy"):
                        ok = False
                        error_msg = f"status={data.get('status')}"
                except Exception:
                    pass
        except requests.exceptions.Timeout:
            error_msg = "timeout"
        except requests.exceptions.ConnectionError:
            error_msg = "connection_error"
        except Exception as e:
            error_msg = str(e)
        
        latency = round((time.time() - t0) * 1000, 2)  # ms
        
        results[name] = {
            "ok": ok,
            "latency_ms": latency,
            "status_code": status_code,
            "error": error_msg,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        if not ok:
            overall_ok = False
    
    # 結果を保存
    latest_file = TEST_RUNNER_DIR / "latest.json"
    latest_file.write_text(
        json.dumps({
            "overall_ok": overall_ok,
            "timestamp": datetime.utcnow().isoformat(),
            "results": results
        }, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    
    return {
        "status": "ok",
        "overall_ok": overall_ok,
        "results": results
    }


@app.get("/test_history")
def test_history(limit: int = 10):
    """テスト履歴を取得（簡易版）"""
    latest_file = TEST_RUNNER_DIR / "latest.json"
    if not latest_file.exists():
        return {"status": "ok", "history": []}
    
    try:
        data = json.loads(latest_file.read_text(encoding="utf-8"))
        return {
            "status": "ok",
            "latest": data
        }
    except Exception:
        return {"status": "ok", "history": []}

