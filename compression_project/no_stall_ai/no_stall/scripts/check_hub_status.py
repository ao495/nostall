"""
check_hub_status.py
Hub APIの状態をチェックするスクリプト

使い方:
    python -m no_stall.scripts.check_hub_status
"""

import sys
import requests
from pathlib import Path

HUB_API_URL = "http://127.0.0.1:8100"


def check_hub_status():
    """Hub APIの状態をチェック"""
    print("=" * 60)
    print("Hub API 状態チェック")
    print("=" * 60)
    
    endpoints = [
        ("/", "ルート"),
        ("/health", "ヘルスチェック"),
        ("/api/minis/list", "Mini一覧"),
    ]
    
    all_ok = True
    
    for endpoint, name in endpoints:
        url = f"{HUB_API_URL}{endpoint}"
        try:
            response = requests.get(url, timeout=2)
            if response.status_code == 200:
                print(f"✅ {name} ({endpoint}): OK")
                data = response.json()
                if endpoint == "/":
                    print(f"   ステータス: {data.get('status', 'unknown')}")
                elif endpoint == "/health":
                    print(f"   サービス: {data.get('service', 'unknown')}")
                elif endpoint == "/api/minis/list":
                    count = data.get("count", 0)
                    print(f"   登録Mini数: {count}")
            else:
                print(f"❌ {name} ({endpoint}): HTTP {response.status_code}")
                all_ok = False
        except requests.exceptions.ConnectionError:
            print(f"❌ {name} ({endpoint}): 接続失敗（Hub APIが起動していません）")
            all_ok = False
        except Exception as e:
            print(f"❌ {name} ({endpoint}): エラー - {e}")
            all_ok = False
    
    print("=" * 60)
    if all_ok:
        print("✅ 全てのエンドポイントが正常に動作しています")
        return True
    else:
        print("❌ 一部のエンドポイントで問題が発生しています")
        print("\nHub APIを起動するには:")
        print("   python -m no_stall.scripts.start_hub_api")
        return False


if __name__ == "__main__":
    success = check_hub_status()
    sys.exit(0 if success else 1)







