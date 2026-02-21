"""Zero-Token Loop 完全テスト - 最終版"""
import requests
import json
import time
import sys

def check_services():
    """全サービスのヘルスチェック"""
    services = {
        "Commander": "http://127.0.0.1:8200/health",
        "ClarifyMini": "http://127.0.0.1:8301/health",
        "CheckMini": "http://127.0.0.1:8303/health",
        "FixMini": "http://127.0.0.1:8302/health",
    }
    
    print("=" * 60)
    print("[Health Checks]")
    print("=" * 60)
    
    all_ok = True
    for name, url in services.items():
        try:
            resp = requests.get(url, timeout=2)
            if resp.status_code == 200:
                print(f"[OK] {name}")
            else:
                print(f"[FAIL] {name}: HTTP {resp.status_code}")
                all_ok = False
        except Exception as e:
            print(f"[FAIL] {name}: {e}")
            all_ok = False
    
    return all_ok

def test_zero_token_loop():
    """Zero-Token Loop テスト"""
    print("\n" + "=" * 60)
    print("[Zero-Token Loop Test]")
    print("=" * 60)
    
    # テストリクエスト
    initial_request = {
        "op": "clarify",
        "intent": "create_mini",
        "args": {
            "text": "GitHubMiniを追加したい。ポートは8412で"
        },
        "mode": "zero_token"
    }
    
    print(f"\n初期リクエスト:")
    print(json.dumps(initial_request, indent=2, ensure_ascii=False))
    
    print("\n" + "=" * 60)
    print("Commander /zero_token/loop に送信中...")
    print("=" * 60)
    
    try:
        response = requests.post(
            "http://127.0.0.1:8200/zero_token/loop",
            json=initial_request,
            params={"max_iterations": 10},
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            print("\n[SUCCESS] Zero-Token Loop 完了!")
            print("=" * 60)
            print("ループ結果:")
            print(json.dumps(result, indent=2, ensure_ascii=False))
            
            # ループ履歴を表示
            if "history" in result:
                print("\n" + "=" * 60)
                print("ループ履歴:")
                print("=" * 60)
                for i, step in enumerate(result["history"], 1):
                    print(f"\n--- Step {i} ---")
                    if isinstance(step, dict):
                        print(f"Result: {step.get('result', 'N/A')}")
                        print(f"Next: {step.get('next', 'N/A')}")
                        print(f"Confidence: {step.get('confidence', 'N/A')}")
                    else:
                        print(f"Step: {step}")
            
            return True
        else:
            print(f"\n[ERROR] HTTP {response.status_code}")
            print(response.text)
            return False
            
    except requests.exceptions.ConnectionError:
        print("\n[ERROR] Commander に接続できません。")
        print("Commander が起動しているか確認してください。")
        print("起動コマンド: python -m uvicorn no_stall.commander:app --host 127.0.0.1 --port 8200")
        return False
    except Exception as e:
        print(f"\n[ERROR] {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("NoStall Zero-Token Loop 完全テスト")
    print("=" * 60)
    
    # ヘルスチェック
    if not check_services():
        print("\n[FAIL] Health checks failed. Please ensure all services are running.")
        sys.exit(1)
    
    # ループテスト
    if test_zero_token_loop():
        print("\n" + "=" * 60)
        print("[SUCCESS] Zero-Token Loop テスト完了!")
        print("=" * 60)
    else:
        print("\n" + "=" * 60)
        print("[FAIL] Zero-Token Loop テスト失敗")
        print("=" * 60)
        sys.exit(1)

