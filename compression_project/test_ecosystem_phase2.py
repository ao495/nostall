#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
NoStall Ecosystem Phase 2 テストスクリプト
"""
import requests
import json
import time
import sys

COMMANDER_URL = "http://127.0.0.1:8200"
PROJECT_MAP_URL = "http://127.0.0.1:8302"
ECOSYSTEM_REPORT_URL = "http://127.0.0.1:8303"
DEPENDENCY_GRAPH_URL = "http://127.0.0.1:8304"
AUTO_CLEAN_URL = "http://127.0.0.1:8305"

def wait_for_service(url, name, timeout=5):
    """サービスが起動するまで待機"""
    for i in range(timeout):
        try:
            r = requests.get(f"{url}/health", timeout=1)
            if r.status_code == 200:
                return True
        except:
            pass
        time.sleep(1)
    print(f"[WARNING] {name} is not running at {url}")
    return False

def test_commander_auto_locate():
    """1. Commander自動ファイル検索のテスト"""
    print("\n" + "="*60)
    print("1. Testing Commander Auto Locate Feature")
    print("="*60)
    
    if not wait_for_service(COMMANDER_URL, "Commander"):
        print("[SKIP] Commander is not running")
        return False
    
    if not wait_for_service(PROJECT_MAP_URL, "ProjectMap Mini"):
        print("[SKIP] ProjectMap Mini is not running")
        return False
    
    try:
        payload = {
            "text": "clarify mini のコードを少し修正したい",
            "operation": "edit"
        }
        
        print(f"Sending request to {COMMANDER_URL}/commander/run")
        print(f"Payload: {json.dumps(payload, ensure_ascii=False, indent=2)}")
        
        r = requests.post(
            f"{COMMANDER_URL}/commander/run",
            json=payload,
            timeout=30
        )
        
        print(f"\nStatus Code: {r.status_code}")
        
        if r.status_code == 200:
            data = r.json()
            print("\nResponse Summary:")
            print(f"  - Status: {data.get('status', 'N/A')}")
            
            # Auto locate関連の情報を確認
            if 'target_file' in data or 'selected_target_file' in data:
                target = data.get('target_file') or data.get('selected_target_file')
                print(f"  - Target File: {target}")
            
            # メトリクス確認
            if '_metrics' in data:
                metrics = data['_metrics']
                print(f"  - Target Detection: {metrics.get('target_detection', False)}")
            
            # ログにauto locateの痕跡があるか確認
            print("\nFull Response (first 500 chars):")
            response_str = json.dumps(data, ensure_ascii=False, indent=2)
            print(response_str[:500] + "..." if len(response_str) > 500 else response_str)
            
            return True
        else:
            print(f"Error Response: {r.text}")
            return False
            
    except Exception as e:
        print(f"[ERROR] {e}")
        return False

def test_ecosystem_report():
    """2. 生態系レポートMiniのテスト"""
    print("\n" + "="*60)
    print("2. Testing Ecosystem Report Mini")
    print("="*60)
    
    if not wait_for_service(ECOSYSTEM_REPORT_URL, "Ecosystem Report"):
        print("[SKIP] Ecosystem Report Mini is not running")
        return False
    
    try:
        start_time = time.time()
        r = requests.get(f"{ECOSYSTEM_REPORT_URL}/report", timeout=10)
        elapsed_ms = (time.time() - start_time) * 1000
        
        print(f"Status Code: {r.status_code}")
        print(f"Response Time: {elapsed_ms:.1f}ms")
        
        if r.status_code == 200:
            data = r.json()
            
            print("\nReport Summary:")
            summary = data.get('summary', {})
            print(f"  - Health Score: {summary.get('health_score', 'N/A')}")
            print(f"  - Orphan Count: {summary.get('orphan_count', 'N/A')}")
            print(f"  - Duplicate Name Count: {summary.get('duplicate_name_count', 'N/A')}")
            print(f"  - Duplicate Hash Count: {summary.get('duplicate_hash_count', 'N/A')}")
            print(f"  - Total Files: {summary.get('total_files', 'N/A')}")
            
            # Markdownレポートの一部を表示
            markdown = data.get('report_markdown', '')
            if markdown:
                print("\nMarkdown Report Preview (first 500 chars):")
                print(markdown[:500] + "..." if len(markdown) > 500 else markdown)
            
            return True
        else:
            print(f"Error Response: {r.text}")
            return False
            
    except Exception as e:
        print(f"[ERROR] {e}")
        return False

def test_dependency_graph():
    """3. 依存グラフMiniのテスト（オプション）"""
    print("\n" + "="*60)
    print("3. Testing Dependency Graph Mini (Optional)")
    print("="*60)
    
    if not wait_for_service(DEPENDENCY_GRAPH_URL, "Dependency Graph"):
        print("[SKIP] Dependency Graph Mini is not running")
        return False
    
    try:
        r = requests.get(f"{DEPENDENCY_GRAPH_URL}/graph", timeout=5)
        print(f"Status Code: {r.status_code}")
        
        if r.status_code == 200:
            data = r.json()
            stats = data.get('stats', {})
            print(f"\nGraph Stats:")
            print(f"  - Total Modules: {stats.get('total_modules', 'N/A')}")
            print(f"  - Total Imports: {stats.get('total_imports', 'N/A')}")
            print(f"  - Unique Modules: {stats.get('unique_modules', 'N/A')}")
            
            dot = data.get('dot', '')
            if dot:
                print(f"\nDOT Preview (first 200 chars):")
                print(dot[:200] + "..." if len(dot) > 200 else dot)
            
            return True
        else:
            print(f"Error Response: {r.text}")
            return False
            
    except Exception as e:
        print(f"[ERROR] {e}")
        return False

def test_auto_clean_dry_run():
    """4. 自動整理Miniのdry_runテスト（オプション）"""
    print("\n" + "="*60)
    print("4. Testing Auto Clean Mini (Dry Run)")
    print("="*60)
    
    if not wait_for_service(AUTO_CLEAN_URL, "Auto Clean"):
        print("[SKIP] Auto Clean Mini is not running")
        return False
    
    try:
        r = requests.post(f"{AUTO_CLEAN_URL}/clean?dry_run=true", timeout=10)
        print(f"Status Code: {r.status_code}")
        
        if r.status_code == 200:
            data = r.json()
            print(f"\nClean Summary:")
            print(f"  - Dry Run: {data.get('dry_run', 'N/A')}")
            print(f"  - Duplicates to Move: {data.get('duplicates_moved', 'N/A')}")
            print(f"  - Orphans to Move: {data.get('orphans_moved', 'N/A')}")
            print(f"  - Backups to Move: {data.get('backups_moved', 'N/A')}")
            
            summary = data.get('summary', {})
            print(f"\nSummary:")
            print(f"  - Total Duplicate Groups: {summary.get('total_duplicate_groups', 'N/A')}")
            print(f"  - Total Orphans: {summary.get('total_orphans', 'N/A')}")
            print(f"  - Total Duplicate Names: {summary.get('total_duplicate_names', 'N/A')}")
            
            return True
        else:
            print(f"Error Response: {r.text}")
            return False
            
    except Exception as e:
        print(f"[ERROR] {e}")
        return False

if __name__ == "__main__":
    print("="*60)
    print("NoStall Ecosystem Phase 2 Test Suite")
    print("="*60)
    
    results = []
    
    # 必須テスト
    results.append(("Commander Auto Locate", test_commander_auto_locate()))
    results.append(("Ecosystem Report", test_ecosystem_report()))
    
    # オプションテスト
    results.append(("Dependency Graph", test_dependency_graph()))
    results.append(("Auto Clean (Dry Run)", test_auto_clean_dry_run()))
    
    # 結果サマリー
    print("\n" + "="*60)
    print("Test Results Summary")
    print("="*60)
    for name, result in results:
        status = "[PASS]" if result else "[FAIL/SKIP]"
        print(f"{status}: {name}")
    
    critical_passed = all(r for name, r in results[:2])
    if critical_passed:
        print("\n[SUCCESS] Critical tests passed!")
    else:
        print("\n[WARNING] Some critical tests failed")
        sys.exit(1)













