"""
test_pdca_execution.py
PDCA Execution ログの生成確認テスト

実際のリクエストを投げて、logs/pdca/execution.jsonl が生成されるか確認する
"""
import requests
import json
import time
from pathlib import Path

# CommanderのベースURL（直接アクセス）
COMMANDER_BASE_URL = "http://127.0.0.1:8200"  # Commander直接の場合

# PDCAログパス
PDCA_LOG_PATH = Path(__file__).parent / "logs" / "pdca" / "execution.jsonl"

def test_pdca_execution():
    """PDCA Executionログの生成テスト"""
    
    print("=" * 60)
    print("PDCA Execution ログ生成テスト")
    print("=" * 60)
    
    # ログファイルの初期行数を取得
    initial_lines = 0
    if PDCA_LOG_PATH.exists():
        with open(PDCA_LOG_PATH, "r", encoding="utf-8") as f:
            initial_lines = len(f.readlines())
        print(f"\n[INFO] 初期ログ行数: {initial_lines}")
    else:
        print(f"\n[INFO] ログファイルがまだ存在しません（初回生成を待ちます）")
    
    # リクエストを送信
    print("\n[1] リクエストを送信中...")
    request_data = {
        "op": "clarify",
        "intent": "test_pdca",
        "args": {
            "text": "PDCAの次ステップを決めて"
        }
    }
    
    try:
        response = requests.post(
            f"{COMMANDER_BASE_URL}/multi/zero_token/route",
            json=request_data,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"[OK] リクエスト成功")
            print(f"    Winner: {result.get('winner', 'N/A')}")
            print(f"    Route: {result.get('route', {}).get('action', 'N/A')}")
        else:
            print(f"[ERROR] リクエスト失敗: {response.status_code}")
            print(f"    {response.text}")
            return False
    
    except Exception as e:
        print(f"[ERROR] リクエストエラー: {e}")
        return False
    
    # 少し待ってからログを確認
    print("\n[2] ログ生成を待機中（3秒）...")
    time.sleep(3)
    
    # ログファイルを確認
    print("\n[3] ログファイルを確認中...")
    
    if not PDCA_LOG_PATH.exists():
        print(f"[ERROR] ログファイルが生成されていません: {PDCA_LOG_PATH}")
        print(f"    ディレクトリが存在するか確認: {PDCA_LOG_PATH.parent}")
        if PDCA_LOG_PATH.parent.exists():
            print(f"    ディレクトリ内容: {list(PDCA_LOG_PATH.parent.iterdir())}")
        return False
    
    # ログの行数を確認
    with open(PDCA_LOG_PATH, "r", encoding="utf-8") as f:
        current_lines = f.readlines()
        new_lines_count = len(current_lines) - initial_lines
    
    print(f"[INFO] 現在のログ行数: {len(current_lines)}")
    print(f"[INFO] 新規追加行数: {new_lines_count}")
    
    if new_lines_count == 0:
        print(f"[WARNING] 新しいログが追加されていません")
        if len(current_lines) > 0:
            print(f"\n[INFO] 最新のログエントリ:")
            try:
                latest = json.loads(current_lines[-1])
                print(f"    Task ID: {latest.get('task_id', 'N/A')[:8]}...")
                print(f"    Commander: {latest.get('commander_id', 'N/A')}")
                print(f"    Route: {latest.get('route', [])}")
                print(f"    Residual: {latest.get('residual', 'N/A')}")
            except Exception as e:
                print(f"    (パースエラー: {e})")
        return False
    
    # 最新のログエントリを表示
    print(f"\n[OK] 新しいログが {new_lines_count} 件追加されました！")
    print("\n" + "=" * 60)
    print("最新の TaskRecord:")
    print("=" * 60)
    
    try:
        latest_record = json.loads(current_lines[-1])
        print(json.dumps(latest_record, indent=2, ensure_ascii=False))
    except Exception as e:
        print(f"[ERROR] ログのパースに失敗: {e}")
        print(f"    生ログ: {current_lines[-1][:200]}...")
        return False
    
    print("\n" + "=" * 60)
    print("[SUCCESS] PDCA Execution ログが正常に生成されました！")
    print("=" * 60)
    
    return True

if __name__ == "__main__":
    success = test_pdca_execution()
    exit(0 if success else 1)

