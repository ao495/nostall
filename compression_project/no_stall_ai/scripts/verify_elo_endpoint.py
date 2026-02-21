"""
verify_elo_endpoint.py
ELOランキングエンドポイントの動作確認スクリプト
"""
import sys
import requests
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

COMMANDER_API_URL = "http://localhost:8000"


def verify_elo_endpoint():
    """ELOランキングエンドポイントの動作確認"""
    print("\n" + "=" * 60)
    print("ELOランキングエンドポイント確認")
    print("=" * 60)
    
    # 1. OpenAPI仕様でエンドポイントが登録されているか確認
    print("\n[1] OpenAPI仕様の確認...")
    try:
        response = requests.get(f"{COMMANDER_API_URL}/openapi.json", timeout=5)
        response.raise_for_status()
        openapi = response.json()
        
        paths = openapi.get("paths", {})
        elo_path = "/api/factory/elo-rankings"
        
        if elo_path in paths:
            print(f"✅ {elo_path} がOpenAPI仕様に登録されています")
            print(f"   メソッド: {list(paths[elo_path].keys())}")
        else:
            print(f"❌ {elo_path} がOpenAPI仕様に見つかりません")
            print(f"   登録されているパス: {list(paths.keys())[:10]}")
            return False
    except Exception as e:
        print(f"❌ OpenAPI仕様の取得に失敗: {e}")
        return False
    
    # 2. ELOランキングエンドポイントの動作確認
    print("\n[2] ELOランキングエンドポイントの動作確認...")
    try:
        response = requests.get(f"{COMMANDER_API_URL}/api/factory/elo-rankings", timeout=10)
        print(f"HTTP Status: {response.status_code}")
        
        if response.status_code != 200:
            print(f"❌ HTTPエラー: {response.status_code}")
            print(f"レスポンス: {response.text[:500]}")
            return False
        
        result = response.json()
        print(f"✅ レスポンス取得成功")
        
        # レスポンス内容の確認
        print(f"\n--- レスポンス内容 ---")
        print(f"Status: {result.get('status')}")
        
        if result.get("status") == "ok":
            rankings = result.get("rankings", [])
            print(f"Rankings: {len(rankings)} 件")
            
            if rankings:
                print("\n--- ランキング詳細 ---")
                for i, ranking in enumerate(rankings[:5], 1):  # 上位5件を表示
                    mini_name = ranking.get("mini_name", "unknown")
                    elo_score = ranking.get("elo_score", 0.0)
                    success_rate = ranking.get("success_rate", 0.0)
                    print(f"  {i}. {mini_name}: ELO={elo_score:.1f}, Success={success_rate:.2f}")
            
            print("\n✅ ELOランキングエンドポイントは正常に動作しています")
            return True
        else:
            print(f"⚠️ ステータスが'ok'ではありません: {result.get('message', 'unknown')}")
            return False
        
    except Exception as e:
        print(f"❌ エンドポイントの確認に失敗: {e}")
        return False


def main():
    """メイン関数"""
    print("\n" + "=" * 60)
    print("ELOランキングエンドポイント検証スクリプト")
    print("=" * 60)
    print("\n⚠️ Commander APIが起動していることを確認してください")
    print(f"   URL: {COMMANDER_API_URL}\n")
    
    result = verify_elo_endpoint()
    
    print("\n" + "=" * 60)
    print("検証結果")
    print("=" * 60)
    print(f"結果: {'✅ PASS' if result else '❌ FAIL'}")
    
    if result:
        print("\n✅ C-2 (ELO Ranking) は正常に動作しています！")
        print("\n次のステップ: C-3 (System-Wide Self-Healing) の実装に進みます")
        return 0
    else:
        print("\n⚠️ 検証に失敗しました")
        print("   Commander APIが再起動されているか確認してください")
        return 1


if __name__ == "__main__":
    sys.exit(main())



