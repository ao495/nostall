# no_stall/scripts/test_auto_maintain.py
"""
自動メンテナンスエンドポイントのテストスクリプト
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
    print("Commander /auto_maintain エンドポイントテスト")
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
    
    # /auto_maintain エンドポイントに送信
    print("\n2. /commander/auto_maintain エンドポイントに送信...")
    try:
        payload = {"max_new_minis": 2}
        
        print(f"   送信データ: max_new_minis={payload['max_new_minis']}")
        print("   実行内容:")
        print("   - PatternDetect Mini → 改善案取得")
        print("   - Commander /improve → Mini生成＆セルフヒール")
        print("   - SynergyUpdater → 相性学習")
        print("   - MiniEvolutionManager → 進化判定")
        print()
        
        response = requests.post(
            f"{commander_url}/commander/auto_maintain",
            json=payload,
            timeout=60  # 時間がかかる可能性があるので長めに
        )
        
        if response.status_code == 200:
            result = response.json()
            report = result.get("report", {})
            
            print("   ✓ リクエスト成功")
            print(f"\n   メンテ結果レポート:")
            print(f"   - 改善案数: {report.get('suggestions_count', 0)}件")
            
            improve_result = report.get("improve_result", {})
            print(f"   - 処理済み: {improve_result.get('processed', 0)}件")
            print(f"   - スキップ: {improve_result.get('skipped', 0)}件")
            print(f"   - 生成: {len(improve_result.get('generated', []))}件")
            
            synergy_result = report.get("synergy_result", {})
            print(f"   - シナジー更新: {synergy_result.get('updated_pairs', 0)}ペア")
            
            evolution_result = report.get("evolution_result", {})
            print(f"   - Elite候補: {len(evolution_result.get('elite_minis', []))}件")
            print(f"   - 淘汰候補: {len(evolution_result.get('replace_candidates', []))}件")
            
            if improve_result.get("generated"):
                print("\n   生成されたMini:")
                for gen in improve_result["generated"]:
                    print(f"   - {gen.get('mini_id', 'unknown')} [{gen.get('priority', 'unknown')}]")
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











