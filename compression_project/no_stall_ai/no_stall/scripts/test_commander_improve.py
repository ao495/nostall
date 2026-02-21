# no_stall/scripts/test_commander_improve.py
"""
Commander /improve エンドポイントのテストスクリプト
"""

import sys
import requests
import json
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from no_stall.mini_services.patterndetect_mini import PatternDetectMini


def main():
    commander_url = "http://127.0.0.1:8200"
    
    print("=" * 60)
    print("Commander /improve エンドポイントテスト")
    print("=" * 60)
    
    # PatternDetect Miniから改善案を取得
    print("\n1. PatternDetect Miniから改善案を取得...")
    try:
        mini = PatternDetectMini(base_dir=BASE)
        result = mini.analyze(n=50)
        
        suggestions = result.get("suggestions", [])
        print(f"   改善案数: {len(suggestions)}件")
        
        if not suggestions:
            print("   改善案がありません。ログを生成してから再実行してください。")
            return
        
        # 改善案を表示
        print("\n   改善案一覧:")
        for i, sug in enumerate(suggestions, 1):
            print(f"   {i}. [{sug.get('priority', 'unknown').upper()}] {sug.get('type', 'unknown')}")
            print(f"      理由: {sug.get('reason', 'N/A')}")
        
    except Exception as e:
        print(f"   ERROR: PatternDetect Miniの実行に失敗: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Commanderのヘルスチェック
    print("\n2. Commanderのヘルスチェック...")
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
    
    # /improve エンドポイントに送信
    print("\n3. /commander/improve エンドポイントに送信...")
    try:
        payload = {
            "suggestions": suggestions
        }
        
        print(f"   送信データ: {len(suggestions)}件の改善案")
        response = requests.post(
            f"{commander_url}/commander/improve",
            json=payload,
            timeout=10
        )
        
        if response.status_code == 200:
            result = response.json()
            print("   ✓ リクエスト成功")
            print(f"\n   処理結果:")
            print(f"   - 処理済み: {result.get('processed', 0)}件")
            print(f"   - スキップ: {result.get('skipped', 0)}件")
            print(f"   - 生成予定: {len(result.get('generated', []))}件")
            print(f"   - エラー: {len(result.get('errors', []))}件")
            
            if result.get('generated'):
                print("\n   生成予定のMini:")
                for gen in result['generated']:
                    print(f"   - {gen.get('type', 'unknown')} [{gen.get('priority', 'unknown')}]")
                    print(f"     理由: {gen.get('reason', 'N/A')}")
            
            if result.get('errors'):
                print("\n   エラー:")
                for err in result['errors']:
                    print(f"   - {err.get('type', 'unknown')}: {err.get('error', 'N/A')}")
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











