"""
test_loop_heal.py
LoopHealMini動作確認スクリプト

PDCAループと完全自律ループの動作確認
"""
import sys
import json
import requests
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

COMMANDER_API_URL = "http://localhost:8000"


def test_loop_heal_only():
    """PDCAループのみをテスト"""
    print("\n" + "=" * 60)
    print("LoopHealMini テスト: PDCAループのみ")
    print("=" * 60)
    
    url = f"{COMMANDER_API_URL}/api/factory/loop-heal"
    
    try:
        print("\n[PDCAループ実行]")
        print(f"URL: {url}")
        print("Parameters: max_iterations=1")
        
        response = requests.post(
            url,
            params={"max_iterations": 1},
            timeout=300  # 5分タイムアウト
        )
        
        print(f"HTTP Status: {response.status_code}")
        
        # レスポンスをJSONファイルに保存（解析用）
        log_file = None
        if response.status_code == 200:
            try:
                result_json = response.json()
                log_dir = BASE / "logs" / "factory_tests"
                log_dir.mkdir(parents=True, exist_ok=True)
                from datetime import datetime
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                log_file = log_dir / f"test_loop_heal_{timestamp}.json"
                with open(log_file, "w", encoding="utf-8") as f:
                    json.dump(result_json, f, indent=2, ensure_ascii=False)
                print(f"\n[保存] 結果を保存しました: {log_file}")
            except Exception as e:
                print(f"\n[警告] 結果の保存に失敗: {e}")
        
        if response.status_code != 200:
            print(f"❌ HTTP Error: {response.status_code}")
            print(f"Response: {response.text[:500]}")
            return False
        
        result = response.json()
        
        print(f"\nStatus: {result.get('status')}")
        print(f"Loop ID: {result.get('loop_id', 'N/A')}")
        
        # イテレーション情報
        if result.get("iterations"):
            print(f"\n--- PDCAイテレーション ---")
            print(f"実行回数: {result.get('iterations')} / {result.get('max_iterations', 'N/A')}")
        
        # PDCA結果
        if result.get("pdca_results"):
            print(f"\n--- PDCA結果詳細 ---")
            for i, pdca_result in enumerate(result["pdca_results"], 1):
                print(f"\n[イテレーション {i}]")
                
                plan = pdca_result.get("plan", {})
                print(f"  Plan: {plan.get('status')} - {plan.get('failed_tests_count', 0)}件の失敗テスト検出")
                if plan.get("actions"):
                    print(f"    改善アクション: {len(plan['actions'])}件")
                    for action in plan["actions"]:
                        print(f"      - {action.get('type')}: {action.get('target')}")
                
                do_result = pdca_result.get("do", {})
                print(f"  Do: {do_result.get('status')} - {do_result.get('actions_executed', 0)}件実行")
                
                check_result = pdca_result.get("check", {})
                if check_result.get("total_tests"):
                    passed = check_result.get("passed", 0)
                    total = check_result.get("total_tests", 0)
                    print(f"  Check: {passed}/{total} テスト成功")
                
                act_result = pdca_result.get("act", {})
                print(f"  Act: 成功={act_result.get('success', False)}, 改善={act_result.get('improvement', 0)}")
        
        # 最終テスト結果
        if result.get("final_test"):
            final = result["final_test"]
            if final.get("total_tests"):
                passed = final.get("passed", 0)
                total = final.get("total_tests", 0)
                success_rate = final.get("success_rate", 0)
                print(f"\n--- 最終テスト結果 ---")
                print(f"成功: {passed}/{total} ({success_rate:.1f}%)")
        
        print(f"\nExecution Time: {result.get('execution_time_ms', 0):.2f}ms")
        
        if result.get("status") == "completed":
            print("\n✅ PDCAループ完了")
            
            # 詳細解析の提案
            if log_file and log_file.exists():
                print(f"\n💡 詳細解析を実行する場合:")
                print(f"   python scripts/analyze_loop_heal_result.py --log")
            
            return True
        else:
            print(f"\n⚠️ PDCAループ警告: {result.get('status')}")
            return False
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_full_loop():
    """完全自律ループ（Restart → Test → Heal）をテスト"""
    print("\n" + "=" * 60)
    print("LoopHealMini テスト: 完全自律ループ")
    print("=" * 60)
    
    url = f"{COMMANDER_API_URL}/api/factory/restart-test-and-heal"
    
    try:
        print("\n[完全自律ループ実行]")
        print(f"URL: {url}")
        print("Parameters: force=false, wait_for_health=true, max_pdca_iterations=1")
        
        response = requests.post(
            url,
            params={
                "force": "false",
                "wait_for_health": "true",
                "max_pdca_iterations": 1
            },
            timeout=600  # 10分タイムアウト（再起動含むため）
        )
        
        print(f"HTTP Status: {response.status_code}")
        
        if response.status_code != 200:
            print(f"❌ HTTP Error: {response.status_code}")
            print(f"Response: {response.text[:500]}")
            return False
        
        result = response.json()
        
        print(f"\nStatus: {result.get('status')}")
        
        # 再起動結果
        if result.get("restart_result"):
            restart = result["restart_result"]
            print(f"\n--- 再起動結果 ---")
            print(f"Status: {restart.get('status')}")
            if restart.get("stop_result"):
                print(f"  停止: {restart['stop_result'].get('status')}")
            if restart.get("start_result"):
                print(f"  起動: {restart['start_result'].get('status')}")
            if restart.get("health_status"):
                print(f"  健康チェック: {restart['health_status'].get('status')}")
        
        # 初期テスト結果
        if result.get("initial_test_result"):
            initial = result["initial_test_result"]
            if initial.get("total_tests"):
                passed = initial.get("passed", 0)
                total = initial.get("total_tests", 0)
                success_rate = initial.get("success_rate", 0)
                print(f"\n--- 初期テスト結果 ---")
                print(f"成功: {passed}/{total} ({success_rate:.1f}%)")
        
        # PDCAループ結果
        if result.get("loop_heal_result"):
            loop_heal = result["loop_heal_result"]
            print(f"\n--- PDCAループ結果 ---")
            print(f"Status: {loop_heal.get('status')}")
            print(f"イテレーション: {loop_heal.get('iterations', 0)}/{loop_heal.get('max_iterations', 0)}")
            
            if loop_heal.get("final_test"):
                final = loop_heal["final_test"]
                if final.get("total_tests"):
                    passed = final.get("passed", 0)
                    total = final.get("total_tests", 0)
                    success_rate = final.get("success_rate", 0)
                    print(f"  最終テスト: {passed}/{total} ({success_rate:.1f}%)")
        
        print(f"\nExecution Time: {result.get('execution_time_ms', 0):.2f}ms")
        
        if result.get("status") == "completed":
            print("\n✅ 完全自律ループ完了")
            return True
        else:
            print(f"\n⚠️ 完全自律ループ警告: {result.get('status')}")
            return False
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """メイン関数"""
    print("\n" + "=" * 60)
    print("LoopHealMini 動作確認スクリプト")
    print("=" * 60)
    print("\n⚠️ Commander APIが起動していることを確認してください")
    print(f"   URL: {COMMANDER_API_URL}\n")
    
    print("テスト手順:")
    print("  1. PDCAループのみをテスト")
    print("  2. 成功したら完全自律ループをテスト")
    print("\n" + "-" * 60)
    
    # 1. PDCAループのみ
    test1_result = test_loop_heal_only()
    
    if test1_result:
        print("\n" + "-" * 60)
        input("\nEnterキーを押すと完全自律ループテストに進みます...")
        
        # 2. 完全自律ループ
        test2_result = test_full_loop()
    else:
        print("\n⚠️ PDCAループテストに失敗したため、完全自律ループはスキップします")
        test2_result = False
    
    # 結果サマリー
    print("\n" + "=" * 60)
    print("テスト結果サマリー")
    print("=" * 60)
    print(f"PDCAループ: {'✅ PASS' if test1_result else '❌ FAIL'}")
    if test1_result:
        print(f"完全自律ループ: {'✅ PASS' if test2_result else '❌ FAIL'}")
    
    if test1_result and (not test2_result or test2_result):
        print("\n✅ LoopHealMiniは正常に動作しています！")
        return 0
    else:
        print("\n⚠️ 一部のテストで問題が発生しました")
        return 1


if __name__ == "__main__":
    sys.exit(main())

