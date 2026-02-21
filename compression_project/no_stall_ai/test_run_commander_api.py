"""
Commander API 起動テストスクリプト
"""
import requests
import time
import sys

def test_commander_api():
    """Commander API が起動しているかテスト"""
    base_url = "http://127.0.0.1:8200"
    
    print("=" * 60)
    print("Commander API 起動テスト")
    print("=" * 60)
    
    # 1. Health check エンドポイントをテスト
    print("\n[1] Health check エンドポイントをテスト...")
    try:
        resp = requests.get(f"{base_url}/commander/health", timeout=5)
        print(f"  Status Code: {resp.status_code}")
        print(f"  Response: {resp.json()}")
        if resp.status_code == 200:
            print("  ✅ Health check 成功")
        else:
            print("  ❌ Health check 失敗")
            return False
    except requests.exceptions.ConnectionError:
        print("  ❌ 接続エラー: Commander API が起動していません")
        print("  起動コマンド: uvicorn no_stall_ai.no_stall.commander_api:app --port 8200")
        return False
    except Exception as e:
        print(f"  ❌ エラー: {e}")
        return False
    
    # 2. Swagger docs をテスト
    print("\n[2] Swagger docs エンドポイントをテスト...")
    try:
        resp = requests.get(f"{base_url}/docs", timeout=5)
        print(f"  Status Code: {resp.status_code}")
        if resp.status_code == 200:
            print("  ✅ Swagger docs アクセス成功")
            print(f"  Body preview: {resp.text[:200]}...")
        else:
            print("  ⚠️  Swagger docs アクセス失敗（APIは動作している可能性あり）")
    except Exception as e:
        print(f"  ⚠️  Swagger docs エラー: {e}")
    
    # 3. OpenAPI JSON をテスト
    print("\n[3] OpenAPI JSON エンドポイントをテスト...")
    try:
        resp = requests.get(f"{base_url}/openapi.json", timeout=5)
        print(f"  Status Code: {resp.status_code}")
        if resp.status_code == 200:
            data = resp.json()
            print(f"  ✅ OpenAPI JSON 取得成功")
            print(f"  API Title: {data.get('info', {}).get('title', 'N/A')}")
            print(f"  API Version: {data.get('info', {}).get('version', 'N/A')}")
            print(f"  Endpoints: {len(data.get('paths', {}))} 個")
        else:
            print("  ⚠️  OpenAPI JSON 取得失敗")
    except Exception as e:
        print(f"  ⚠️  OpenAPI JSON エラー: {e}")
    
    print("\n" + "=" * 60)
    print("テスト完了")
    print("=" * 60)
    
    return True

if __name__ == "__main__":
    success = test_commander_api()
    sys.exit(0 if success else 1)














