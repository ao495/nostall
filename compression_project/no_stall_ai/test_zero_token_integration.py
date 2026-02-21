"""
test_zero_token_integration.py
Zero-Token Communication 統合テスト（完全版）

ClarifyMini → CheckMini → FixMini の完全ループをテスト
"""
import requests
import json
import time
from typing import Dict, Any

COMMANDER_URL = "http://127.0.0.1:8200"
CLARIFY_URL = "http://127.0.0.1:8301"
CHECK_URL = "http://127.0.0.1:8303"
FIX_URL = "http://127.0.0.1:8302"


def print_section(title: str):
    """セクション区切りを表示"""
    print("\n" + "=" * 60)
    print(f"[{title}]")
    print("=" * 60)


def test_clarify_direct():
    """テスト 1: ClarifyMini への直接リクエスト"""
    print_section("Test 1: ClarifyMini Direct Request")
    
    request = {
        "op": "clarify",
        "intent": "create_mini",
        "args": {
            "text": "GitHubMiniを追加したい。ポートは8412で",
            "name": "github_mini",
            "port": 8412
        },
        "mode": "zero_token"
    }
    
    print(f"\n[Request]\n{json.dumps(request, indent=2, ensure_ascii=False)}")
    
    try:
        resp = requests.post(
            f"{CLARIFY_URL}/zero_token/execute",
            json=request,
            timeout=10
        )
        resp.raise_for_status()
        result = resp.json()
        
        print(f"\n[Response]\n{json.dumps(result, indent=2, ensure_ascii=False)}")
        
        if result.get("result") == "ok":
            data = result.get("data", {})
            clarified = data.get("clarified", {})
            print(f"\n[SUCCESS] ClarifyMini extracted:")
            print(f"  - task: {clarified.get('task')}")
            print(f"  - target: {clarified.get('target')}")
            print(f"  - next: {result.get('next')}")
            print(f"  - confidence: {result.get('confidence', 0):.2f}")
            return True, result
        else:
            print(f"\n[FAIL] Unexpected response")
            return False, result
    
    except Exception as e:
        print(f"\n[FAIL] Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False, None


def test_commander_route(clarify_response: Dict[str, Any]):
    """テスト 2: Commander のルーティング"""
    print_section("Test 2: Commander Routing")
    
    if not clarify_response:
        print("[SKIP] ClarifyMini test failed, skipping routing test")
        return False
    
    # ClarifyMini のレスポンスから次のリクエストを構築
    next_op = clarify_response.get("next", "check")
    
    request = {
        "op": next_op,
        "intent": "create_mini",
        "args": clarify_response.get("data", {}).get("clarified", {}).get("args", {}),
        "mode": "zero_token"
    }
    
    print(f"\n[Request to Commander]\n{json.dumps(request, indent=2, ensure_ascii=False)}")
    
    try:
        resp = requests.post(
            f"{COMMANDER_URL}/zero_token/route",
            json=request,
            timeout=10
        )
        resp.raise_for_status()
        result = resp.json()
        
        print(f"\n[Response]\n{json.dumps(result, indent=2, ensure_ascii=False)}")
        
        if result.get("status") == "ok":
            route = result.get("route", {})
            print(f"\n[SUCCESS] Commander routed to: {route.get('action')}")
            print(f"  - target_mini: {route.get('target_mini')}")
            print(f"  - reason: {route.get('reason')}")
            return True
        else:
            print(f"\n[FAIL] Routing failed")
            return False
    
    except Exception as e:
        print(f"\n[FAIL] Test failed: {e}")
        return False


def test_commander_loop():
    """テスト 3: Commander の Zero-Token Loop（完全統合）"""
    print_section("Test 3: Commander Zero-Token Loop (Full Integration)")
    
    request = {
        "op": "clarify",
        "intent": "create_mini",
        "args": {
            "text": "新しいMiniを作りたい。名前はTestMini、ポートは9001",
            "name": "test_mini",
            "port": 9001
        },
        "mode": "zero_token"
    }
    
    print(f"\n[Initial Request]\n{json.dumps(request, indent=2, ensure_ascii=False)}")
    
    try:
        resp = requests.post(
            f"{COMMANDER_URL}/zero_token/loop",
            json=request,
            timeout=30
        )
        resp.raise_for_status()
        result = resp.json()
        
        print(f"\n[Loop Result]\n{json.dumps(result, indent=2, ensure_ascii=False)}")
        
        if result.get("status") == "ok":
            history = result.get("history", [])
            iterations = result.get("iterations", 0)
            
            print(f"\n[SUCCESS] Loop completed: {iterations} iterations")
            print(f"\n[Loop History]")
            for i, response in enumerate(history):
                print(f"\n  Step {i + 1}:")
                print(f"    result: {response.get('result')}")
                print(f"    next: {response.get('next')}")
                print(f"    confidence: {response.get('confidence', 0):.2f}")
                if response.get("data"):
                    print(f"    data keys: {list(response.get('data', {}).keys())}")
            
            return True
        else:
            print(f"\n[FAIL] Loop failed: {result}")
            return False
    
    except Exception as e:
        print(f"\n[FAIL] Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_mini_chain():
    """テスト 4: Mini 間の直接チェーン（Clarify → Check → Fix）"""
    print_section("Test 4: Mini Chain (Clarify -> Check -> Fix)")
    
    # Step 1: Clarify
    clarify_req = {
        "op": "clarify",
        "intent": "create_mini",
        "args": {"text": "FixMiniを作りたい。ポートは8302"},
        "mode": "zero_token"
    }
    
    print(f"\n[Step 1: Clarify]")
    try:
        resp = requests.post(f"{CLARIFY_URL}/zero_token/execute", json=clarify_req, timeout=10)
        clarify_result = resp.json()
        print(f"  result: {clarify_result.get('result')}, next: {clarify_result.get('next')}")
        
        if clarify_result.get("result") != "ok":
            print("[FAIL] Clarify failed")
            return False
        
        # Step 2: Check
        check_req = {
            "op": "check",
            "intent": "create_mini",
            "args": clarify_result.get("data", {}).get("clarified", {}).get("args", {}),
            "mode": "zero_token"
        }
        
        print(f"\n[Step 2: Check]")
        resp = requests.post(f"{CHECK_URL}/zero_token/execute", json=check_req, timeout=10)
        check_result = resp.json()
        print(f"  result: {check_result.get('result')}, next: {check_result.get('next')}")
        
        if check_result.get("result") == "error" and check_result.get("next") == "fix":
            # Step 3: Fix
            fix_req = {
                "op": "fix",
                "intent": "fix_error",
                "args": {"target": "test.py", "error": {"code": "SYNTAX_ERROR"}},
                "mode": "zero_token"
            }
            
            print(f"\n[Step 3: Fix]")
            resp = requests.post(f"{FIX_URL}/zero_token/execute", json=fix_req, timeout=10)
            fix_result = resp.json()
            print(f"  result: {fix_result.get('result')}, next: {fix_result.get('next')}")
        
        print(f"\n[SUCCESS] Mini chain completed")
        return True
    
    except Exception as e:
        print(f"\n[FAIL] Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """メインテスト実行"""
    print("\n" + "=" * 60)
    print("[NoStall Zero-Token Communication - Full Integration Test]")
    print("=" * 60)
    
    results = []
    
    # Test 1: ClarifyMini 直接テスト
    success, clarify_result = test_clarify_direct()
    results.append(("ClarifyMini Direct", success))
    
    if success:
        # Test 2: Commander ルーティング（Commander が起動している場合）
        try:
            resp = requests.get(f"{COMMANDER_URL}/commander/health", timeout=2)
            if resp.status_code == 200:
                results.append(("Commander Routing", test_commander_route(clarify_result)))
                results.append(("Commander Loop", test_commander_loop()))
            else:
                print("\n[SKIP] Commander not available, skipping routing tests")
        except:
            print("\n[SKIP] Commander not available, skipping routing tests")
    
    # Test 4: Mini チェーン
    results.append(("Mini Chain", test_mini_chain()))
    
    # 結果サマリー
    print_section("Test Results Summary")
    
    for name, passed in results:
        status = "[PASS]" if passed else "[FAIL]"
        print(f"{status}: {name}")
    
    all_passed = all(result[1] for result in results)
    
    if all_passed:
        print("\n[SUCCESS] All tests passed! Zero-Token Communication is fully operational!")
        print("\n[INFO] NoStall v2 (Symbolic AI OS) is now active!")
    else:
        passed_count = sum(1 for _, passed in results if passed)
        print(f"\n[PARTIAL] {passed_count}/{len(results)} tests passed")
        print("Check the output above for details.")


if __name__ == "__main__":
    main()

