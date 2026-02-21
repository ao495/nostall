"""Zero-Token Loop 完全テスト"""
import requests
import json
import time

# テストリクエスト
initial_request = {
    "op": "clarify",
    "intent": "create_mini",
    "args": {
        "text": "GitHubMiniを追加したい。ポートは8412で"
    },
    "mode": "zero_token"
}

print("=" * 60)
print("NoStall Zero-Token Loop 完全テスト")
print("=" * 60)
print(f"\n初期リクエスト:")
print(json.dumps(initial_request, indent=2, ensure_ascii=False))

# Commander の /zero_token/loop エンドポイントに送信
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
        if "loop_result" in result and "history" in result["loop_result"]:
            print("\n" + "=" * 60)
            print("ループ履歴:")
            print("=" * 60)
            for i, step in enumerate(result["loop_result"]["history"], 1):
                print(f"\n--- Step {i} ---")
                print(f"Request: {step.get('request', {}).get('op', 'N/A')}")
                print(f"Response: result={step.get('response', {}).get('result', 'N/A')}, next={step.get('response', {}).get('next', 'N/A')}")
    else:
        print(f"\n[ERROR] HTTP {response.status_code}")
        print(response.text)
        
except requests.exceptions.ConnectionError:
    print("\n[ERROR] Commander に接続できません。")
    print("Commander が起動しているか確認してください。")
    print("起動コマンド: python -m uvicorn no_stall.commander:app --host 127.0.0.1 --port 8200")
except Exception as e:
    print(f"\n[ERROR] {e}")
    import traceback
    traceback.print_exc()
