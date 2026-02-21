"""
test_meta_recovery.py
AutoHealMini-C (C-1) 検証スクリプト

Commander協調復旧システムの動作確認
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


def test_meta_recovery():
    """メタ復旧をテスト"""
    print("\n" + "=" * 60)
    print("AutoHealMini-C (C-1) 検証: Meta Recovery テスト")
    print("=" * 60)
    
    url = f"{COMMANDER_API_URL}/api/factory/meta-recovery"
    
    try:
        print("\n[メタ復旧実行]")
        print(f"Request URL: {url}")
        response = requests.post(url, timeout=30)
        
        print(f"HTTP Status Code: {response.status_code}")
        
        if response.status_code != 200:
            print(f"❌ HTTP Error: {response.status_code}")
            print(f"Response Text: {response.text[:500]}")
            return False
        
        try:
            result = response.json()
        except Exception as json_error:
            print(f"❌ JSON Parse Error: {json_error}")
            print(f"Response Text: {response.text[:500]}")
            return False
        
        print(f"Status: {result.get('status')}")
        
        # エラーの場合、詳細を表示
        if result.get('status') == 'error' or result.get('status') is None:
            print(f"⚠️ Error Details:")
            print(f"  Message: {result.get('message', 'N/A')}")
            print(f"  Error Type: {result.get('error_type', 'N/A')}")
            print(f"  Full Response: {json.dumps(result, indent=2, ensure_ascii=False)[:500]}")
            return False
        
        # Mini Status確認（詳細表示）
        if result.get("monitoring") and result["monitoring"].get("minis_status"):
            minis_status = result["monitoring"]["minis_status"]
            print(f"\n--- Mini状態一覧 ---")
            for mini_name, is_healthy in minis_status.items():
                status_icon = "✅" if is_healthy else "❌"
                print(f"  {status_icon} {mini_name}: {'正常' if is_healthy else '異常'}")
        
        # Monitoring結果確認
        if result.get("monitoring"):
            monitoring = result["monitoring"]
            print(f"\n--- Monitoring結果 ---")
            overall_health = monitoring.get('overall_health', {})
            print(f"Overall Health: {overall_health.get('status', 'unknown')}")
            print(f"Health Score: {overall_health.get('score', 0):.2f}")
            print(f"Healthy Minis: {overall_health.get('healthy_count', 0)} / {overall_health.get('total_count', 0)}")
            print(f"Anomalies: {len(monitoring.get('anomalies', []))} 件")
            
            # Impact Analysis確認
            if monitoring.get("impact_analysis"):
                impact = monitoring["impact_analysis"]
                print(f"Impact Level: {impact.get('impact_level', 'unknown')}")
                if impact.get('affected_minis'):
                    print(f"Affected Minis: {', '.join(impact['affected_minis'])}")
            
            if monitoring.get("anomalies"):
                print("\n検出された異常:")
                for anomaly in monitoring["anomalies"]:
                    print(f"  - {anomaly.get('mini_name')}: {anomaly.get('type')} (severity: {anomaly.get('severity')})")
        
        # Recovery結果確認
        if result.get("recovery"):
            recovery = result["recovery"]
            print(f"\n--- Recovery結果 ---")
            print(f"Commands Issued: {recovery.get('commands_issued', 0)}")
            print(f"Commands Executed: {recovery.get('commands_executed', 0)}")
            
            if recovery.get("overall_recovery"):
                overall = recovery["overall_recovery"]
                print(f"Recovery Rate: {overall.get('recovery_rate', 0):.2f}")
                print(f"Recovery Status: {overall.get('status', 'unknown')}")
                print(f"Successful Recoveries: {overall.get('successful_count', 0)} / {overall.get('total_count', 0)}")
            
            # Execution Results確認（詳細）
            if recovery.get("execution_results"):
                print(f"\n実行結果詳細:")
                for i, exec_result in enumerate(recovery["execution_results"], 1):
                    cmd = exec_result.get("command", {})
                    print(f"  [{i}] Target: {cmd.get('target', 'unknown')}")
                    print(f"      Status: {exec_result.get('status', 'unknown')}")
                    print(f"      Recovered: {'✅' if exec_result.get('recovered', False) else '❌'}")
        
        # Execution Time確認
        print(f"\nExecution Time: {result.get('execution_time_ms', 0):.2f}ms")
        
        if result.get("status") == "ok":
            print("\n✅ Meta Recovery 成功")
            return True
        else:
            print(f"\n⚠️ Meta Recovery 警告: {result.get('message', 'unknown')}")
            return False
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def main():
    """メイン検証関数"""
    print("\n" + "=" * 60)
    print("AutoHealMini-C (C-1) 検証スクリプト")
    print("=" * 60)
    print("\n⚠️ 注意: Commander APIが起動していることを確認してください")
    print("   URL: http://localhost:8000\n")
    
    # メタ復旧テスト
    test_result = test_meta_recovery()
    
    # 結果サマリー
    print("\n" + "=" * 60)
    print("検証結果サマリー")
    print("=" * 60)
    print(f"Meta Recovery: {'✅ PASS' if test_result else '❌ FAIL'}")
    
    if test_result:
        print("\n✅ すべての検証が完了しました！")
        print("\n次のステップ:")
        print("  - C-2: 復旧ELOスコアリングの実装")
        print("  - C-3: System-Wide Self-Healingの実装")
        return 0
    else:
        print("\n⚠️ 一部の検証で問題が発生しました")
        return 1


if __name__ == "__main__":
    sys.exit(main())

