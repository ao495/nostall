# no_stall/scripts/test_synergy_update.py
"""
シナジー更新エンドポイントのテストスクリプト
"""

import sys
import requests
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))


def main():
    commander_url = "http://127.0.0.1:8200"
    
    print("=" * 60)
    print("Commander /update_synergy エンドポイントテスト")
    print("=" * 60)
    
    # Commanderのヘルスチェック
    print("\n1. Commanderのヘルスチェック...")
    try:
        response = requests.get(f"{commander_url}/health", timeout=2)
        if response.status_code == 200:
            print("   ✓ Commander is running")
        else:
            print(f"   ✗ Commander returned status {response.status_code}")
            return
    except requests.exceptions.ConnectionError:
        print("   ✗ Commander is not running")
        print("   Start Commander first: python -m no_stall.commander")
        return
    except Exception as e:
        print(f"   ✗ Error: {e}")
        return
    
    # /update_synergy エンドポイントに送信
    print("\n2. /commander/update_synergy エンドポイントに送信...")
    try:
        payload = {"days": 3}
        
        print(f"   送信データ: days={payload['days']}")
        response = requests.post(
            f"{commander_url}/commander/update_synergy",
            json=payload,
            timeout=10
        )
        
        if response.status_code == 200:
            result = response.json()
            print("   ✓ リクエスト成功")
            print(f"\n   処理結果:")
            print(f"   - 更新ペア数: {result.get('updated_pairs', 0)}件")
            print(f"   - 集計日数: {result.get('days', 0)}日")
        else:
            print(f"   ✗ リクエスト失敗: {response.status_code}")
            print(f"   レスポンス: {response.text}")
            
    except Exception as e:
        print(f"   ✗ エラー: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "=" * 60)
    print("テスト完了")
    print("=" * 60)


if __name__ == "__main__":
    main()

