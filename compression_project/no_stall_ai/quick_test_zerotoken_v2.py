"""
quick_test_zerotoken_v2.py
ZeroToken v2 のクイックテスト

Commanderが起動している状態で、簡単なループを実行してZeroToken v2統計を確認
"""
import requests
import json
import time
import sys
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

COMMANDER_URL = "http://127.0.0.1:8200"

def test_zerotoken_v2_loop():
    """ZeroToken v2ループをテスト実行"""
    print("[ZeroToken v2 クイックテスト]")
    print(f"Commander URL: {COMMANDER_URL}")
    print()
    
    # テストリクエスト
    test_requests = [
        {
            "intent": "create_mini",
            "args": {
                "name": "test_mini_ztv2",
                "description": "Quick test for ZeroToken v2"
            }
        },
        {
            "intent": "check_code",
            "args": {
                "target": "test_file.py",
                "checks": ["syntax", "lint"]
            }
        },
    ]
    
    print("テストループを実行中...")
    print()
    
    for i, request_data in enumerate(test_requests, 1):
        print(f"[テスト {i}/{len(test_requests)}] {request_data['intent']}")
        try:
            response = requests.post(
                f"{COMMANDER_URL}/zero_token/loop",
                json=request_data,
                timeout=60
            )
            response.raise_for_status()
            result = response.json()
            
            print(f"  Status: {result.get('status', 'unknown')}")
            print(f"  Iterations: {result.get('iterations', 0)}")
            print(f"  Duration: {result.get('duration_ms', 0):.1f}ms")
            
            # ZeroToken統計を確認（レスポンスには含まれない可能性があるため、ログから確認）
            print("  [Note] ZeroToken統計はログから確認してください")
            print()
            
        except requests.exceptions.ConnectionError:
            print(f"  [ERROR] Commanderに接続できません")
            print(f"  Commanderが起動しているか確認してください: {COMMANDER_URL}")
            return False
        except Exception as e:
            print(f"  [ERROR] {e}")
            return False
        
        time.sleep(1)  # 少し待機
    
    print("[完了] テストループの実行が完了しました")
    print()
    print("次のコマンドで統計を確認してください:")
    print("  python test_zerotoken_v2.py")
    print()
    print("または、ダッシュボードで確認:")
    print("  streamlit run loop_dashboard.py")
    print("  → タブ13「ZeroToken v2通信コスト」を開く")
    
    return True

if __name__ == "__main__":
    success = test_zerotoken_v2_loop()
    sys.exit(0 if success else 1)




