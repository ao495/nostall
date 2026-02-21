"""
check_loop_heal_endpoint.py
loop-healエンドポイントの登録状況を確認
"""
import sys
import requests
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

COMMANDER_API_URL = "http://localhost:8000"


def check_endpoint():
    """エンドポイントの登録状況を確認"""
    print("\n" + "=" * 70)
    print("LoopHeal エンドポイント登録確認")
    print("=" * 70)
    
    try:
        # 1. OpenAPI仕様を取得
        print("\n[1] OpenAPI仕様を取得...")
        response = requests.get(f"{COMMANDER_API_URL}/openapi.json", timeout=5)
        
        if response.status_code != 200:
            print(f"❌ OpenAPI取得失敗: HTTP {response.status_code}")
            return False
        
        openapi_spec = response.json()
        paths = openapi_spec.get("paths", {})
        
        # 2. loop-heal エンドポイントを検索
        print("\n[2] loop-heal エンドポイントを検索...")
        loop_heal_paths = [
            path for path in paths.keys()
            if "loop" in path.lower() and "heal" in path.lower()
        ]
        
        if loop_heal_paths:
            print(f"✅ loop-heal エンドポイントが見つかりました:")
            for path in loop_heal_paths:
                methods = list(paths[path].keys())
                print(f"   {path} [{', '.join(methods).upper()}]")
        else:
            print("❌ loop-heal エンドポイントが見つかりません（OpenAPI仕様に登録されていません）")
            
            # 全factoryエンドポイントを表示
            print("\n[参考] /api/factory 配下のエンドポイント一覧:")
            factory_paths = [path for path in paths.keys() if "/api/factory" in path]
            if factory_paths:
                print(f"   （{len(factory_paths)}個のエンドポイントが見つかりました）")
                for path in sorted(factory_paths):
                    methods = list(paths[path].keys())
                    print(f"   {path} [{', '.join(methods).upper()}]")
            else:
                print("   ❌ /api/factory 配下のエンドポイントが見つかりません")
                print("   → factory_router が include_router されていない可能性があります")
        
        # 3. 実際にエンドポイントにアクセスしてみる
        print("\n[3] エンドポイントにアクセス...")
        test_response = requests.post(
            f"{COMMANDER_API_URL}/api/factory/loop-heal",
            params={"max_iterations": 1},
            timeout=10
        )
        
        print(f"   HTTP Status: {test_response.status_code}")
        if test_response.status_code == 404:
            print("   ❌ 404 Not Found - エンドポイントが登録されていません")
            print(f"   レスポンス本文: {test_response.text[:200]}")
            print("\n   💡 考えられる原因:")
            print("      - Commander APIが再起動されていない（古いプロセスが残っている）")
            print("      - factory_router の include_router が実行されていない")
            print("      - パスが異なる場所に登録されている")
            return False
        elif test_response.status_code == 200:
            print("   ✅ 200 OK - エンドポイントは正常に動作しています")
            try:
                result = test_response.json()
                status = result.get("status", "unknown")
                print(f"   レスポンス status: {status}")
                if status == "error":
                    message = result.get("message", "")
                    error_type = result.get("error_type", "")
                    print(f"   エラー種別: {error_type}")
                    print(f"   メッセージ: {message[:100]}")
            except:
                print(f"   レスポンス（JSON解析失敗）: {test_response.text[:200]}")
            return True
        else:
            print(f"   ⚠️ HTTP {test_response.status_code} - 予期しないステータスコード")
            print(f"   レスポンス本文: {test_response.text[:200]}")
            return False
        
    except requests.exceptions.ConnectionError:
        print("❌ Commander APIに接続できません")
        print(f"   URL: {COMMANDER_API_URL}")
        print("   → Commander APIが起動しているか確認してください")
        return False
    except Exception as e:
        print(f"❌ エラー: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = check_endpoint()
    sys.exit(0 if success else 1)

