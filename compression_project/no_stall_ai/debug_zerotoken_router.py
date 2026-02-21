"""
debug_zerotoken_router.py
ZeroToken Router のデバッグスクリプト

進化ループが動作しない原因を特定するための診断ツール
"""
import requests
import json
import sys
from typing import Dict, Any

COMMANDER = "http://127.0.0.1:8201"

def print_section(title: str):
    """セクション区切りを表示"""
    print("\n" + "=" * 60)
    print(title)
    print("=" * 60)

def safe_request(method: str, url: str, **kwargs) -> Dict[str, Any]:
    """安全にリクエストを送信（エラーハンドリング付き）"""
    try:
        if method.upper() == "GET":
            resp = requests.get(url, timeout=5, **kwargs)
        elif method.upper() == "POST":
            resp = requests.post(url, timeout=10, **kwargs)
        else:
            return {"error": f"Unsupported method: {method}"}
        
        if resp.status_code == 200:
            return resp.json()
        else:
            return {
                "error": f"HTTP {resp.status_code}",
                "detail": resp.text[:200] if resp.text else "No response body"
            }
    except requests.exceptions.ConnectionError:
        return {"error": "Connection refused - Commander may not be running"}
    except requests.exceptions.Timeout:
        return {"error": "Request timeout"}
    except Exception as e:
        return {"error": str(e)}

def main():
    print_section("ZeroToken Router Debug Tool")
    
    # 1. Commander の基本状態確認
    print("\n[Step 1] Checking Commander status...")
    try:
        health = safe_request("GET", f"{COMMANDER}/health")
        if "error" not in health:
            print("[OK] Commander is running")
        else:
            print(f"[ERROR] Commander health check failed: {health.get('error')}")
    except Exception as e:
        print(f"[ERROR] Failed to check Commander: {e}")
    
    # 2. Mini の登録状態確認
    print("\n[Step 2] Checking registered Minis...")
    minis_status = safe_request("GET", f"{COMMANDER}/api/minis/list")
    if "error" not in minis_status:
        minis = minis_status.get("minis", {})
        # minis が辞書の場合は値のリストに変換
        if isinstance(minis, dict):
            minis_list = list(minis.values())
        else:
            minis_list = minis if isinstance(minis, list) else []
        
        print(f"[OK] Found {len(minis_list)} registered Minis")
        if minis_list:
            print("\nRegistered Minis:")
            for mini in minis_list[:5]:  # 最初の5個だけ表示
                name = mini.get("name", mini.get("mini_id", "unknown"))
                port = mini.get("port", "N/A")
                status = mini.get("status", "unknown")
                print(f"  - {name}: port={port}, status={status}")
            if len(minis_list) > 5:
                print(f"  ... and {len(minis_list) - 5} more")
        else:
            print("  [WARN] Minis list is empty")
    else:
        print(f"[ERROR] Failed to get Minis list: {minis_status.get('error')}")
    
    # 3. ZeroTokenRouter の設定確認（存在する場合）
    print("\n[Step 3] Checking ZeroTokenRouter configuration...")
    # このエンドポイントが存在しない可能性があるので、エラーハンドリングを追加
    router_config = safe_request("GET", f"{COMMANDER}/api/zero_token/config")
    if "error" not in router_config:
        print("[OK] ZeroTokenRouter config retrieved")
        print(json.dumps(router_config, indent=2, ensure_ascii=False))
    else:
        print(f"[WARN] ZeroTokenRouter config endpoint not available: {router_config.get('error')}")
        print("  (This endpoint may not be implemented yet)")
    
    # 4. AnswerPool の状態確認
    print("\n[Step 4] Checking AnswerPool status...")
    answer_pool_stats = safe_request("GET", f"{COMMANDER}/api/answer_pool/statistics")
    if "error" not in answer_pool_stats:
        stats = answer_pool_stats.get("statistics", {})
        count = stats.get("total_answers", 0)
        print(f"[OK] AnswerPool has {count} answers")
        if count > 0:
            print(f"  - Average confidence: {stats.get('average_confidence', 0):.2f}")
            print(f"  - Service types: {stats.get('service_types', [])}")
        else:
            print("  [WARN] AnswerPool is empty (this is the problem!)")
    else:
        print(f"[ERROR] Failed to get AnswerPool stats: {answer_pool_stats.get('error')}")
    
    # 5. zero_token/loop のテスト実行
    print("\n[Step 5] Testing zero_token/loop...")
    test_request = {
        "op": "analyze",
        "intent": "test_debug",
        "args": {
            "target": "デバッグテスト",
            "text": "これはデバッグ用のテストリクエストです"
        },
        "mode": "zero_token"
    }
    
    loop_result = safe_request("POST", f"{COMMANDER}/zero_token/loop", json=test_request, params={"max_iterations": 2})
    if "error" not in loop_result:
        print("[OK] zero_token/loop executed successfully")
        print(f"  Status: {loop_result.get('status', 'unknown')}")
        print(f"  Final: {loop_result.get('final', 'unknown')}")
        history = loop_result.get("history", [])
        print(f"  History length: {len(history)}")
        if history:
            print("  Last step:")
            last = history[-1]
            print(f"    - Mini: {last.get('mini_id', 'unknown')}")
            print(f"    - Result: {last.get('result', 'unknown')}")
            print(f"    - Next: {last.get('next', 'unknown')}")
    else:
        print(f"[ERROR] zero_token/loop failed: {loop_result.get('error')}")
        print(f"  Detail: {loop_result.get('detail', 'No detail')}")
    
    # 6. AnswerPool の再確認（loop実行後）
    print("\n[Step 6] Re-checking AnswerPool after loop...")
    answer_pool_stats2 = safe_request("GET", f"{COMMANDER}/api/answer_pool/statistics")
    if "error" not in answer_pool_stats2:
        stats2 = answer_pool_stats2.get("statistics", {})
        count2 = stats2.get("total_answers", 0)
        print(f"[OK] AnswerPool now has {count2} answers")
        if count2 > count:
            print(f"  [OK] Answers increased by {count2 - count} (loop worked!)")
        else:
            print(f"  [ERROR] Answers did not increase (loop did not add to AnswerPool)")
    
    # 7. Commander ログの確認（可能な場合）
    print("\n[Step 7] Summary and recommendations...")
    print("\n" + "=" * 60)
    print("Diagnosis Summary")
    print("=" * 60)
    
    # 診断結果をまとめる
    issues = []
    if "error" in minis_status:
        issues.append("Cannot connect to Commander or /api/minis/list endpoint")
    elif minis_status.get("minis", []):
        mini_count = len(minis_status.get("minis", []))
        if mini_count == 0:
            issues.append("No Minis registered in Commander")
    else:
        issues.append("Minis list is empty or malformed")
    
    if "error" not in answer_pool_stats:
        if answer_pool_stats.get("statistics", {}).get("total_answers", 0) == 0:
            issues.append("AnswerPool is empty - Mini responses are not being added")
    
    if "error" in loop_result:
        issues.append(f"zero_token/loop failed: {loop_result.get('error')}")
    elif loop_result.get("history", []):
        if len(loop_result.get("history", [])) == 0:
            issues.append("zero_token/loop executed but no history was generated")
    
    if issues:
        print("\n[WARN] Issues found:")
        for i, issue in enumerate(issues, 1):
            print(f"  {i}. {issue}")
    else:
        print("\n[OK] No obvious issues detected")
    
    print("\n" + "=" * 60)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n\n[ERROR] Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

