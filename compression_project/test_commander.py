#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Commander Auto Locate Test Script
PowerShellのHTTP/JSON問題を回避して、Pythonネイティブでテスト
"""
import requests
import json
import sys

def test_commander_auto_locate():
    """Commander自動ファイル検索機能のテスト"""
    url = "http://127.0.0.1:8200/commander/run"
    
    payload = {
        "text": "clarify mini のコードを少し修正したい",
        "operation": "edit"
    }
    
    print("=" * 60)
    print("Commander Auto Locate Test")
    print("=" * 60)
    print(f"\nRequest URL: {url}")
    print(f"Payload:")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    print("\nSending request...")
    
    try:
        res = requests.post(url, json=payload, timeout=30)
        
        print(f"\nStatus Code: {res.status_code}")
        print("\n=== Commander Response ===")
        
        try:
            response_data = res.json()
            print(json.dumps(response_data, ensure_ascii=False, indent=2))
            
            # 自動ファイル検索関連の情報を確認
            print("\n=== Auto Locate Check ===")
            
            # ログにauto locateの痕跡があるか確認
            response_str = json.dumps(response_data, ensure_ascii=False)
            if "auto" in response_str.lower() or "locate" in response_str.lower():
                print("[OK] Auto locate related keywords found in response")
            
            # メトリクス確認
            if "_metrics" in response_data:
                metrics = response_data["_metrics"]
                print(f"  Metrics: {json.dumps(metrics, ensure_ascii=False, indent=2)}")
            
            # ステータス確認
            if response_data.get("status") == "ok":
                print("\n[OK] Commander responded successfully!")
                return True
            else:
                print(f"\n[WARNING] Status: {response_data.get('status', 'unknown')}")
                if "detail" in response_data:
                    print(f"  Detail: {response_data['detail']}")
                return False
                
        except json.JSONDecodeError as e:
            print("Raw response:")
            print(res.text)
            print(f"\nError parsing JSON: {e}")
            return False
            
    except requests.exceptions.ConnectionError:
        print("\n[ERROR] Connection Error: Commander is not running!")
        print("Please start Commander with: .\\scripts\\run_commander.ps1")
        return False
    except requests.exceptions.Timeout:
        print("\n[ERROR] Timeout: Commander took too long to respond")
        return False
    except Exception as e:
        print(f"\n[ERROR] Error: {e}")
        return False

def test_commander_health():
    """Commanderヘルスチェック"""
    print("\n" + "=" * 60)
    print("Commander Health Check")
    print("=" * 60)
    
    try:
        res = requests.get("http://127.0.0.1:8200/health", timeout=5)
        print(f"Status Code: {res.status_code}")
        if res.status_code == 200:
            print("Response:")
            print(json.dumps(res.json(), ensure_ascii=False, indent=2))
            return True
        else:
            print(f"Error: {res.text}")
            return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("NoStall Commander Test Suite")
    print("=" * 60)
    
    # まずヘルスチェック
    health_ok = test_commander_health()
    
    if not health_ok:
        print("\n⚠ Commander is not running. Please start it first:")
        print("  .\\scripts\\run_commander.ps1")
        sys.exit(1)
    
    # 自動ファイル検索テスト
    print("\n")
    success = test_commander_auto_locate()
    
    if success:
        print("\n" + "=" * 60)
        print("[SUCCESS] Test completed successfully!")
        print("=" * 60)
    else:
        print("\n" + "=" * 60)
        print("[WARNING] Test completed with warnings")
        print("=" * 60)
        # Clarify Miniが起動していない可能性があるので、exit(1)はしない
        print("\nNote: If you see 'No Clarify Mini' error, start Clarify Mini:")
        print("  .\\scripts\\run_mini_clarify_001.ps1")

