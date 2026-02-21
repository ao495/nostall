"""
Relay Manager テストスクリプト
"""
from no_stall_ai.no_stall.relay_manager import RelayManager


def test_relay_manager():
    """RelayManager の動作確認"""
    print("=" * 60)
    print("Relay Manager テスト")
    print("=" * 60)
    
    # RelayManager インスタンスを作成
    relay_manager = RelayManager(enable_meta=True)
    
    # テストデータ
    test_text = "テストです"
    test_operation = "summarize"
    
    print(f"\n[テスト] text: {test_text}")
    print(f"[テスト] operation: {test_operation}")
    print("\n[実行] RelayManager.run() を実行中...\n")
    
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
    print(f"Resolved at: {result.get('resolved_at')}")
    print(f"\nHistory ({len(result.get('history', []))} entries):")
    for i, entry in enumerate(result.get('history', []), 1):
        print(f"  [{i}] {entry.get('level')}: {entry.get('status')} - {entry.get('error', 'OK')}")
    
    if result.get('result'):
        print(f"\nResult preview: {str(result.get('result'))[:200]}...")
    
    print("\n" + "=" * 60)
    
    return result


if __name__ == "__main__":
    test_relay_manager()














