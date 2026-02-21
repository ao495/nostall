"""
api_check.py
API動作テストモジュール
"""
import requests
import json
import time


def safe_get(url: str, timeout: float = 3.0) -> tuple:
    """安全にGETリクエストを送信"""
    try:
        r = requests.get(url, timeout=timeout)
        return r.status_code, r.text
    except Exception as e:
        return None, str(e)


def safe_post(url: str, body: dict, timeout: float = 10.0) -> tuple:
    """安全にPOSTリクエストを送信"""
    try:
        r = requests.post(url, json=body, timeout=timeout)
        return r.status_code, r.text
    except Exception as e:
        return None, str(e)


def run_api_tests() -> dict:
    """
    APIテストを実行
    
    Returns
    -------
    dict
        テスト結果の辞書
    """
    results = {}

    tests = {
        "hub_health": {
            "method": "GET",
            "url": "http://127.0.0.1:8100/health",
            "body": None
        },
        "commander_health": {
            "method": "GET",
            "url": "http://127.0.0.1:8200/health",
            "body": None
        },
        "commander_run": {
            "method": "POST",
            "url": "http://127.0.0.1:8200/commander/run",
            "body": {"text": "hello", "operation": "summarize"}
        },
        "projectmap_health": {
            "method": "GET",
            "url": "http://127.0.0.1:8302/health",
            "body": None
        },
        "clarify_health": {
            "method": "GET",
            "url": "http://127.0.0.1:8101/health",
            "body": None
        },
    }

    for name, test in tests.items():
        print(f"  Testing {name}...", end="", flush=True)
        
        start_time = time.time()
        
        if test["method"] == "GET":
            status, raw = safe_get(test["url"])
        else:
            status, raw = safe_post(test["url"], test["body"])
        
        elapsed = time.time() - start_time
        
        # レスポンスをパース（可能な場合）
        parsed = None
        if raw:
            try:
                parsed = json.loads(raw)
            except:
                pass
        
        results[name] = {
            "status": status,
            "raw": raw[:200] if raw and len(raw) > 200 else raw,  # 長い場合は切り詰め
            "parsed": parsed,
            "elapsed": elapsed
        }
        
        if status and 200 <= status < 300:
            print(f" OK ({elapsed:.2f}s)")
        else:
            print(f" FAIL (status={status})")
    
    return results













