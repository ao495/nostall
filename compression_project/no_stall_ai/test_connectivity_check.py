"""
test_connectivity_check.py
Connectivity Checker のテストスクリプト
"""
from no_stall_ai.no_stall.mini_connectivity import ConnectivityChecker
import json


def test_connectivity_checker():
    """ConnectivityChecker の動作確認"""
    print("=" * 60)
    print("Connectivity Checker テスト")
    print("=" * 60)
    
    # ConnectivityChecker インスタンスを作成
    checker = ConnectivityChecker(
        hub_api_url="http://127.0.0.1:8100",
        timeout=5.0
    )
    
    print("\n[1] Mini一覧の取得テスト")
    print("-" * 60)
    mini_list = checker.get_mini_list()
    print(f"Status: {mini_list.get('status')}")
    print(f"Minis count: {len(mini_list.get('minis', {}))}")
    
    if mini_list.get("status") == "ok":
        print("\nMini一覧:")
        for mini_id, mini_info in mini_list.get("minis", {}).items():
            print(f"  - {mini_id}: {mini_info.get('host')}:{mini_info.get('port')}")
    
    print("\n[2] 全体導通チェックテスト")
    print("-" * 60)
    result = checker.check_overall_connectivity()
    
    print(f"Status: {result.status}")
    print(f"Total minis: {result.total_minis}")
    print(f"Available minis: {result.available_minis}")
    print(f"Failed minis: {result.failed_minis}")
    
    if result.error_summary:
        print(f"Error summary: {result.error_summary}")
    
    print("\n[3] Mini詳細")
    print("-" * 60)
    for mini_detail in result.mini_details:
        print(f"\nMini: {mini_detail['mini_id']}")
        print(f"  Status: {mini_detail['status']}")
        print(f"  OK endpoints: {mini_detail['ok_count']}/{mini_detail['total_count']}")
        for endpoint, endpoint_result in mini_detail['endpoints'].items():
            status = endpoint_result.get('status', 'unknown')
            response_time = endpoint_result.get('response_time_ms', 'N/A')
            error = endpoint_result.get('error', '')
            print(f"    {endpoint}: {status} ({response_time}ms)" + (f" - {error}" if error else ""))
    
    print("\n[4] 経路チェック結果")
    print("-" * 60)
    path_check = result.overall_path_check
    print(f"Status: {path_check['status']}")
    print(f"OK paths: {path_check['ok_paths']}/{path_check['total_paths']}")
    
    print("\n" + "=" * 60)
    print("テスト完了")
    print("=" * 60)
    
    # JSON形式で結果を出力
    print("\n[結果JSON]")
    print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    
    return result


if __name__ == "__main__":
    test_connectivity_checker()














