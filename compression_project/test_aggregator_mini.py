"""
Aggregator Mini の動作テストスクリプト
"""

import requests
import json
import time

BASE_URL = "http://127.0.0.1:8320"

def test_health():
    """Step 1: ヘルスチェック"""
    print("\n=== Step 1: Health Check ===")
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        print(f"Status: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
        return response.status_code == 200
    except Exception as e:
        print(f"Error: {e}")
        return False

def test_aggregate():
    """Step 2: /aggregate テスト"""
    print("\n=== Step 2: /aggregate Test ===")
    try:
        # 複数のMini出力を送信
        test_cases = [
            {
                "mini_name": "clarify_mini",
                "output": "テスト出力1: 明確化完了",
                "metadata": {"success": True, "latency_ms": 400, "cost_score": 0.1}
            },
            {
                "mini_name": "pattern_detect_mini",
                "output": "テスト出力2: パターン検出完了",
                "metadata": {"success": True, "latency_ms": 600, "cost_score": 0.2}
            },
            {
                "mini_name": "rules_mini",
                "output": "テスト出力3: ルール適用完了",
                "metadata": {"success": True, "latency_ms": 300, "cost_score": 0.15}
            },
        ]
        
        for i, test_case in enumerate(test_cases, 1):
            print(f"\n  Test {i}: {test_case['mini_name']}")
            response = requests.post(
                f"{BASE_URL}/aggregate",
                json=test_case,
                timeout=5
            )
            print(f"  Status: {response.status_code}")
            result = response.json()
            print(f"  Response: {json.dumps(result, indent=2, ensure_ascii=False)}")
            time.sleep(0.5)  # 少し待機
        
        return True
    except Exception as e:
        print(f"Error: {e}")
        return False

def test_next_step():
    """Step 3: /next_step テスト"""
    print("\n=== Step 3: /next_step Test ===")
    try:
        # GET版
        print("\n  GET /next_step")
        response = requests.get(
            f"{BASE_URL}/next_step",
            params={"current_task": "test_task"},
            timeout=5
        )
        print(f"  Status: {response.status_code}")
        result = response.json()
        print(f"  Response: {json.dumps(result, indent=2, ensure_ascii=False)}")
        
        # POST版
        print("\n  POST /next_step")
        response = requests.post(
            f"{BASE_URL}/next_step",
            json={"current_task": "test_task", "context": {"test": "value"}},
            timeout=5
        )
        print(f"  Status: {response.status_code}")
        result = response.json()
        print(f"  Response: {json.dumps(result, indent=2, ensure_ascii=False)}")
        
        return True
    except Exception as e:
        print(f"Error: {e}")
        return False

def test_log_score():
    """Step 4: /log_score テスト"""
    print("\n=== Step 4: /log_score Test ===")
    try:
        test_cases = [
            {
                "mini_name": "clarify_mini",
                "success": True,
                "score": 0.8,
                "metadata": {"latency_ms": 400}
            },
            {
                "mini_name": "pattern_detect_mini",
                "success": False,
                "score": 0.3,
                "metadata": {"latency_ms": 800}
            },
        ]
        
        for i, test_case in enumerate(test_cases, 1):
            print(f"\n  Test {i}: {test_case['mini_name']}")
            response = requests.post(
                f"{BASE_URL}/log_score",
                json=test_case,
                timeout=5
            )
            print(f"  Status: {response.status_code}")
            result = response.json()
            print(f"  Response: {json.dumps(result, indent=2, ensure_ascii=False)}")
            time.sleep(0.5)
        
        return True
    except Exception as e:
        print(f"Error: {e}")
        return False

def test_state():
    """Step 5: /state テスト"""
    print("\n=== Step 5: /state Test ===")
    try:
        response = requests.get(f"{BASE_URL}/state", timeout=5)
        print(f"Status: {response.status_code}")
        result = response.json()
        print(f"Response: {json.dumps(result, indent=2, ensure_ascii=False)}")
        return True
    except Exception as e:
        print(f"Error: {e}")
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("Aggregator Mini 動作テスト")
    print("=" * 60)
    
    # 各ステップを実行
    results = []
    results.append(("Health Check", test_health()))
    time.sleep(1)
    
    results.append(("Aggregate", test_aggregate()))
    time.sleep(1)
    
    results.append(("Next Step", test_next_step()))
    time.sleep(1)
    
    results.append(("Log Score", test_log_score()))
    time.sleep(1)
    
    results.append(("State", test_state()))
    
    # 結果サマリー
    print("\n" + "=" * 60)
    print("テスト結果サマリー")
    print("=" * 60)
    for name, success in results:
        status = "[PASS]" if success else "[FAIL]"
        print(f"{name}: {status}")
    
    all_passed = all(result[1] for result in results)
    print("\n" + "=" * 60)
    if all_passed:
        print("[SUCCESS] すべてのテストが成功しました！")
    else:
        print("[WARNING] 一部のテストが失敗しました。")
    print("=" * 60)

