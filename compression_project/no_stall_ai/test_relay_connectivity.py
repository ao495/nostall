"""
test_relay_connectivity.py
RelayManager の Connectivity 統合テスト
"""
from no_stall_ai.no_stall.relay_manager import RelayManager
import json


def test_relay_manager_with_connectivity():
    """RelayManager の Connectivity 統合動作確認"""
    print("=" * 60)
    print("Relay Manager Connectivity 統合テスト")
    print("=" * 60)
    
    # RelayManager インスタンスを作成（Connectivity Check 有効）
    relay_manager = RelayManager(
        enable_meta=True,
        enable_connectivity_check=True,
        hub_api_url="http://127.0.0.1:8100"
    )
    
    print("\n[1] RelayManager の初期化確認")
    print("-" * 60)
    print(f"Enable Meta: {relay_manager.enable_meta}")
    print(f"Enable Connectivity Check: {relay_manager.enable_connectivity_check}")
    print(f"Connectivity Checker: {relay_manager.connectivity_checker is not None}")
    
    # テストデータ
    test_text = "昨日AI会議で3つの改善案が出ました。"
    test_operation = "summarize"
    
    print("\n[2] Relay 実行テスト")
    print("-" * 60)
    print(f"Text: {test_text}")
    print(f"Operation: {test_operation}")
    print("\n実行中...\n")
    
    # リレー実行
    result = relay_manager.run(
        text=test_text,
        operation=test_operation,
        max_retries=3
    )
    
    # 結果を表示
    print("=" * 60)
    print("結果")
    print("=" * 60)
    print(f"Status: {result.get('status')}")
    print(f"Resolved At: {result.get('resolved_at')}")
    
    history = result.get('history', [])
    print(f"\nHistory ({len(history)} entries):")
    for i, entry in enumerate(history, 1):
        level = entry.get('level', 'unknown')
        status = entry.get('status', 'unknown')
        timestamp = entry.get('timestamp', 'N/A')
        error = entry.get('error', '')
        
        print(f"\n  [{i}] {level}")
        print(f"      Status: {status}")
        print(f"      Timestamp: {timestamp}")
        if error:
            print(f"      Error: {error}")
        
        # Connectivity check の詳細を表示
        if level == "connectivity.check":
            detail = entry.get('detail', {})
            if detail:
                print(f"      Total Minis: {detail.get('total_minis', 0)}")
                print(f"      Available Minis: {detail.get('available_minis', 0)}")
                print(f"      Failed Minis: {detail.get('failed_minis', 0)}")
    
    if result.get('result'):
        result_preview = str(result.get('result'))[:200]
        print(f"\nResult Preview: {result_preview}...")
    
    print("\n" + "=" * 60)
    print("テスト完了")
    print("=" * 60)
    
    # JSON形式で結果を出力
    print("\n[結果JSON]")
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    
    return result


def test_relay_manager_without_connectivity():
    """Connectivity Check 無効でのテスト"""
    print("\n" + "=" * 60)
    print("Relay Manager テスト（Connectivity Check 無効）")
    print("=" * 60)
    
    # RelayManager インスタンスを作成（Connectivity Check 無効）
    relay_manager = RelayManager(
        enable_meta=True,
        enable_connectivity_check=False
    )
    
    print(f"Enable Connectivity Check: {relay_manager.enable_connectivity_check}")
    print(f"Connectivity Checker: {relay_manager.connectivity_checker is None}")
    
    test_text = "テストです"
    result = relay_manager.run(
        text=test_text,
        operation="summarize",
        max_retries=3
    )
    
    print(f"\nStatus: {result.get('status')}")
    print(f"Resolved At: {result.get('resolved_at')}")
    print(f"History entries: {len(result.get('history', []))}")
    
    return result


if __name__ == "__main__":
    test_relay_manager_with_connectivity()
    test_relay_manager_without_connectivity()














