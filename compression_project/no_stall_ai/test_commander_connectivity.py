"""
test_commander_connectivity.py
Commander API の Connectivity 統合テスト
"""
import requests
import json


def test_commander_health():
    """Commander API の /commander/health エンドポイントをテスト"""
    print("=" * 60)
    print("Commander API Health Check テスト")
    print("=" * 60)
    
    base_url = "http://127.0.0.1:8200"
    
    print("\n[1] Health Check エンドポイントをテスト")
    print("-" * 60)
    
    try:
        resp = requests.get(f"{base_url}/commander/health", timeout=10)
        resp.encoding = "utf-8"
        resp.raise_for_status()
        data = resp.json()
        
        print(f"Status Code: {resp.status_code}")
        print(f"Commander Status: {data.get('status')}")
        print(f"Commander Running: {data.get('commander')}")
        
        connectivity = data.get('connectivity', {})
        if connectivity:
            print(f"\nConnectivity Status: {connectivity.get('status')}")
            print(f"Total Minis: {connectivity.get('total_minis', 0)}")
            print(f"Available Minis: {connectivity.get('available_minis', 0)}")
            print(f"Failed Minis: {connectivity.get('failed_minis', 0)}")
            
            if connectivity.get('error_summary'):
                print(f"Error Summary: {connectivity.get('error_summary')}")
        
        print("\n[結果JSON]")
        print(json.dumps(data, indent=2, ensure_ascii=False))
        
        return data
        
    except requests.exceptions.ConnectionError:
        print("❌ 接続エラー: Commander API が起動していません")
        print("起動コマンド: uvicorn no_stall_ai.no_stall.commander_api:app --host 127.0.0.1 --port 8200 --reload")
        return None
    except Exception as e:
        print(f"❌ エラー: {e}")
        return None


def test_commander_relay_with_connectivity():
    """Commander API の /commander/relay エンドポイントをテスト（Connectivity統合）"""
    print("\n" + "=" * 60)
    print("Commander API Relay テスト（Connectivity統合）")
    print("=" * 60)
    
    base_url = "http://127.0.0.1:8200"
    
    print("\n[2] Relay エンドポイントをテスト")
    print("-" * 60)
    
    test_payload = {
        "text": "昨日AI会議で3つの改善案が出ました。",
        "operation": "summarize",
        "max_retries": 3
    }
    
    try:
        resp = requests.post(
            f"{base_url}/commander/relay",
            json=test_payload,
            timeout=30
        )
        resp.encoding = "utf-8"
        resp.raise_for_status()
        data = resp.json()
        
        print(f"Status Code: {resp.status_code}")
        print(f"Result Status: {data.get('status')}")
        print(f"Resolved At: {data.get('resolved_at')}")
        print(f"Fallback: {data.get('fallback', False)}")
        
        history = data.get('history', [])
        print(f"\nHistory ({len(history)} entries):")
        for i, entry in enumerate(history, 1):
            level = entry.get('level', 'unknown')
            status = entry.get('status', 'unknown')
            error = entry.get('error', '')
            print(f"  [{i}] {level}: {status}" + (f" - {error}" if error else ""))
        
        if data.get('result'):
            result_preview = str(data.get('result'))[:200]
            print(f"\nResult Preview: {result_preview}...")
        
        print("\n[結果JSON]")
        print(json.dumps(data, indent=2, ensure_ascii=False))
        
        return data
        
    except requests.exceptions.ConnectionError:
        print("❌ 接続エラー: Commander API が起動していません")
        return None
    except Exception as e:
        print(f"❌ エラー: {e}")
        return None


if __name__ == "__main__":
    test_commander_health()
    test_commander_relay_with_connectivity()














