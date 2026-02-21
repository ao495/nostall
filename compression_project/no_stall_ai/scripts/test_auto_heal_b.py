"""
test_auto_heal_b.py
AutoHealMini-B 検証スクリプト

学習機能とPattern Registry統合を検証
"""
import sys
import json
import time
from pathlib import Path
import requests

# プロジェクトルートを取得
BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

# Commander APIのURL
COMMANDER_API_URL = "http://localhost:8000"


def test_auto_heal_with_timeout_error():
    """timeout_errorでの自己修復をテスト"""
    print("\n" + "=" * 60)
    print("AutoHealMini-B 検証: timeout_error テスト")
    print("=" * 60)
    
    url = f"{COMMANDER_API_URL}/api/factory/auto-heal"
    
    # 同じエラーを3回送信して学習を確認
    for i in range(3):
        print(f"\n[試行 {i+1}/3]")
        try:
            response = requests.post(
                url,
                json={
                    "log_content": "ERROR: Timeout detected during build",
                    "test_results": None
                },
                timeout=10
            )
            response.raise_for_status()
            result = response.json()
            
            print(f"Status: {result.get('status')}")
            
            # Issue Detection確認
            if result.get("details", {}).get("issue"):
                issue = result["details"]["issue"]
                print(f"Issue Count: {issue.get('issue_count', 0)}")
                if issue.get("issues"):
                    for iss in issue["issues"]:
                        print(f"  - Error Type: {iss.get('error_type')}")
            
            # Analysis確認
            if result.get("details", {}).get("analysis"):
                analysis = result["details"]["analysis"]
                print(f"Severity: {analysis.get('severity')}")
                recommended_actions = analysis.get("recommended_actions", [])
                print(f"Recommended Actions: {recommended_actions}")
                
                if recommended_actions:
                    print("✅ Recommended actions found!")
                else:
                    print("⚠️ No recommended actions (first time or not analyzed)")
                
                # Learned Strategy確認
                learned_strategy = analysis.get("learned_strategy")
                if learned_strategy:
                    print(f"✅ Learned Strategy: {learned_strategy.get('pattern_hash')}")
                    print(f"   Success Rate: {learned_strategy.get('success_rate', 0):.2f}")
                    print(f"   Execution Count: {learned_strategy.get('execution_count', 0)}")
                else:
                    print("ℹ️ No learned strategy yet (first time)")
            
            time.sleep(1)
            
        except Exception as e:
            print(f"❌ Error: {e}")
            return False
    
    return True


def test_preventive_check():
    """予防チェックをテスト"""
    print("\n" + "=" * 60)
    print("AutoHealMini-B 検証: Preventive Check テスト")
    print("=" * 60)
    
    url = f"{COMMANDER_API_URL}/api/factory/auto-heal/preventive"
    
    try:
        response = requests.post(url, timeout=10)
        response.raise_for_status()
        result = response.json()
        
        print(f"Status: {result.get('status')}")
        print(f"Message: {result.get('message')}")
        
        if result.get("diagnostics"):
            diagnostics = result["diagnostics"]
            print("\nDiagnostics:")
            for key, value in diagnostics.items():
                print(f"  {key}: {value}")
            
            if diagnostics.get("warning"):
                print(f"\n⚠️ Warning: {diagnostics['warning']}")
            else:
                print("\n✅ No warnings")
        
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def check_pattern_registry():
    """Pattern Registryを確認"""
    print("\n" + "=" * 60)
    print("AutoHealMini-B 検証: Pattern Registry 確認")
    print("=" * 60)
    
    registry_file = BASE / "pattern_registry.json"
    
    if not registry_file.exists():
        print("❌ pattern_registry.json not found")
        return False
    
    try:
        with open(registry_file, "r", encoding="utf-8") as f:
            registry = json.load(f)
        
        # AutoHealパターンを検索
        auto_heal_patterns = []
        for pattern_hash, pattern_data in registry.items():
            if isinstance(pattern_data, dict):
                metadata = pattern_data.get("metadata", {})
                if metadata.get("operation") == "auto_heal":
                    auto_heal_patterns.append({
                        "pattern_hash": pattern_hash,
                        "pattern": pattern_data
                    })
        
        if auto_heal_patterns:
            print(f"✅ AutoHealパターン: {len(auto_heal_patterns)} 件見つかりました")
            
            for p in auto_heal_patterns:
                pattern = p["pattern"]
                metadata = pattern.get("metadata", {})
                
                print(f"\n--- Pattern: {p['pattern_hash']} ---")
                print(f"Error Type: {metadata.get('error_type')}")
                print(f"Success Rate: {pattern.get('success_rate', 0):.2f}")
                print(f"Execution Count: {pattern.get('execution_count', 0)}")
                print(f"Recovery Count: {metadata.get('recovery_count', 0)}")
                print(f"Fix Actions: {metadata.get('fix_actions', [])}")
                print(f"Avg Duration: {pattern.get('avg_duration_ms', 0):.2f}ms")
        else:
            print("ℹ️ AutoHealパターンはまだ記録されていません")
            print("   （これは正常です。初回実行時はパターンがまだ登録されていません）")
        
        return True
        
    except Exception as e:
        print(f"❌ Error reading pattern_registry.json: {e}")
        return False


def main():
    """メイン検証関数"""
    print("\n" + "=" * 60)
    print("AutoHealMini-B 検証スクリプト")
    print("=" * 60)
    print("\n⚠️ 注意: Commander APIが起動していることを確認してください")
    print("   URL: http://localhost:8000\n")
    
    # 1. timeout_errorテスト
    test1_result = test_auto_heal_with_timeout_error()
    
    # 2. 予防チェックテスト
    test2_result = test_preventive_check()
    
    # 3. Pattern Registry確認
    test3_result = check_pattern_registry()
    
    # 結果サマリー
    print("\n" + "=" * 60)
    print("検証結果サマリー")
    print("=" * 60)
    print(f"1. timeout_errorテスト: {'✅ PASS' if test1_result else '❌ FAIL'}")
    print(f"2. Preventive Check: {'✅ PASS' if test2_result else '❌ FAIL'}")
    print(f"3. Pattern Registry確認: {'✅ PASS' if test3_result else '❌ FAIL'}")
    
    if test1_result and test2_result and test3_result:
        print("\n✅ すべての検証が完了しました！")
        return 0
    else:
        print("\n⚠️ 一部の検証で問題が発生しました")
        return 1


if __name__ == "__main__":
    sys.exit(main())



