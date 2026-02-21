#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ProjectMap Mini テストスクリプト
"""
import requests
import json
import time
import sys
from pathlib import Path

BASE_URL = "http://127.0.0.1:8302"
MAX_RETRIES = 10
RETRY_DELAY = 2

def wait_for_service(url, max_retries=MAX_RETRIES, delay=RETRY_DELAY):
    """サービスが起動するまで待機"""
    for i in range(max_retries):
        try:
            r = requests.get(f"{url}/health", timeout=2)
            if r.status_code == 200:
                return True
        except Exception:
            pass
        if i < max_retries - 1:
            print(f"Waiting for service... ({i+1}/{max_retries})")
            time.sleep(delay)
    return False

def test_health():
    """1. /health エンドポイントのテスト"""
    print("\n" + "="*60)
    print("1. Testing /health endpoint")
    print("="*60)
    try:
        r = requests.get(f"{BASE_URL}/health", timeout=5)
        print(f"Status Code: {r.status_code}")
        data = r.json()
        print("Response:")
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return True
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_scan(force=True):
    """2. /scan エンドポイントのテスト"""
    print("\n" + "="*60)
    print(f"2. Testing /scan endpoint (force={force})")
    print("="*60)
    try:
        r = requests.post(
            f"{BASE_URL}/scan",
            json={"force": force},
            timeout=300  # スキャンは時間がかかる可能性がある
        )
        print(f"Status Code: {r.status_code}")
        data = r.json()
        print("Response Summary:")
        summary = data.get("summary", {})
        print(f"  - Cached: {data.get('cached', False)}")
        print(f"  - Files Count: {summary.get('files_count', 0)}")
        print(f"  - Dirs Count: {summary.get('dirs_count', 0)}")
        print(f"  - Duplicate Names: {len(summary.get('duplicates_by_name', {}))}")
        print(f"  - Duplicate Hashes: {len(summary.get('duplicates_by_hash', {}))}")
        print(f"  - Orphan Python Files: {len(summary.get('orphan_py', []))}")
        return True
    except Exception as e:
        print(f"[ERROR] Error: {e}")
        return False

def check_cache():
    """3. キャッシュファイルの確認"""
    print("\n" + "="*60)
    print("3. Checking cache file")
    print("="*60)
    cache_path = Path(".nostall/project_map.json")
    if cache_path.exists():
        print(f"[OK] Cache file exists: {cache_path}")
        try:
            with cache_path.open("r", encoding="utf-8") as f:
                cache_data = json.load(f)
            summary = cache_data.get("summary", {})
            print(f"  - Files: {summary.get('files_count', 0)}")
            print(f"  - Dirs: {summary.get('dirs_count', 0)}")
            print(f"  - Generated At: {summary.get('generated_at', 'N/A')}")
            return True
        except Exception as e:
            print(f"[ERROR] Error reading cache: {e}")
            return False
    else:
        print(f"[ERROR] Cache file not found: {cache_path}")
        return False

def test_map():
    """4. /map エンドポイントのテスト"""
    print("\n" + "="*60)
    print("4. Testing /map endpoint")
    print("="*60)
    try:
        r = requests.get(f"{BASE_URL}/map", timeout=10)
        print(f"Status Code: {r.status_code}")
        data = r.json()
        summary = data.get("summary", {})
        print("Map Summary:")
        print(f"  - Files: {summary.get('files_count', 0)}")
        print(f"  - Dirs: {summary.get('dirs_count', 0)}")
        print(f"  - Files in map: {len(data.get('files', []))}")
        print(f"  - Dirs in map: {len(data.get('dirs', []))}")
        print(f"  - Import relations: {len(data.get('imports', {}))}")
        return True
    except Exception as e:
        print(f"[ERROR] Error: {e}")
        return False

def test_find():
    """5. /find エンドポイントのテスト"""
    print("\n" + "="*60)
    print("5. Testing /find endpoint")
    print("="*60)
    try:
        r = requests.post(
            f"{BASE_URL}/find",
            json={"name": "commander", "ext": ".py"},
            timeout=5
        )
        print(f"Status Code: {r.status_code}")
        data = r.json()
        print(f"Found {data.get('count', 0)} files")
        if data.get('count', 0) > 0:
            print("Sample results:")
            for result in data.get('results', [])[:3]:
                print(f"  - {result.get('path')}")
        return True
    except Exception as e:
        print(f"[ERROR] Error: {e}")
        return False

def test_recommendations():
    """6. /recommendations エンドポイントのテスト"""
    print("\n" + "="*60)
    print("6. Testing /recommendations endpoint")
    print("="*60)
    try:
        r = requests.get(f"{BASE_URL}/recommendations", timeout=5)
        print(f"Status Code: {r.status_code}")
        data = r.json()
        recs = data.get('recommendations', [])
        print(f"Found {len(recs)} recommendation categories")
        for rec in recs:
            print(f"\n  Type: {rec.get('type')}")
            print(f"  Message: {rec.get('message', '')[:80]}...")
            if 'paths' in rec:
                print(f"  Items: {len(rec.get('paths', []))}")
            elif 'items' in rec:
                print(f"  Items: {len(rec.get('items', []))}")
        return True
    except Exception as e:
        print(f"[ERROR] Error: {e}")
        return False

if __name__ == "__main__":
    print("="*60)
    print("ProjectMap Mini Test Suite")
    print("="*60)
    
    # サービスが起動するまで待機
    print("\nWaiting for ProjectMap Mini to start...")
    if not wait_for_service(BASE_URL):
        print("\n[ERROR] ProjectMap Mini is not running!")
        print("Please start it with: .\\scripts\\run_project_map_mini.ps1")
        sys.exit(1)
    
    print("[OK] Service is running!\n")
    
    # テスト実行
    results = []
    results.append(("Health Check", test_health()))
    results.append(("Scan", test_scan(force=True)))
    results.append(("Cache File", check_cache()))
    results.append(("Map", test_map()))
    results.append(("Find", test_find()))
    results.append(("Recommendations", test_recommendations()))
    
    # 結果サマリー
    print("\n" + "="*60)
    print("Test Results Summary")
    print("="*60)
    for name, result in results:
        status = "[PASS]" if result else "[FAIL]"
        print(f"{status}: {name}")
    
    all_passed = all(r for _, r in results)
    if all_passed:
        print("\n[SUCCESS] All tests passed!")
    else:
        print("\n[WARNING] Some tests failed")
        sys.exit(1)

