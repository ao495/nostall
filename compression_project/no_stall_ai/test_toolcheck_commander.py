"""
test_toolcheck_commander.py
ToolCheck Mini Commander統合テスト
"""
import sys
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except AttributeError:
        import os
        os.environ['PYTHONIOENCODING'] = 'utf-8'

try:
    from no_stall_ai.no_stall.commander.dispatcher import dispatch_task
    from no_stall_ai.no_stall.commander.router import get_mini_class
except ImportError as e:
    print(f"[ERROR] インポートエラー: {e}")
    sys.exit(1)


def test_command(user_input: str):
    """コマンドをテスト"""
    print(f"\n{'='*60}")
    print(f"テスト: {user_input}")
    print('='*60)
    
    # タスク意図を検出
    intent = dispatch_task(user_input)
    if not intent:
        print(f"[ERROR] タスク意図が見つかりません: {user_input}")
        return False
    
    print(f"[INFO] 検出された意図: {json.dumps(intent, ensure_ascii=False, indent=2)}")
    
    mini_name = intent.get("mini")
    task_name = intent.get("task")
    
    # Miniクラスを取得
    mini_class = get_mini_class(mini_name)
    if not mini_class:
        print(f"[ERROR] Mini '{mini_name}' が利用できません")
        return False
    
    print(f"[INFO] Miniクラス取得成功: {mini_class.__name__}")
    
    # Miniインスタンスを作成
    try:
        mini_instance = mini_class()
        print(f"[INFO] Miniインスタンス作成成功")
    except Exception as e:
        print(f"[ERROR] Miniインスタンス作成失敗: {e}")
        return False
    
    # Commander形式のhandle_taskを呼び出し
    kwargs = {k: v for k, v in intent.items() if k not in ("mini", "task")}
    print(f"[INFO] タスク実行: task={task_name}, kwargs={kwargs}")
    
    try:
        result = mini_instance.handle_task_commander(task_name, **kwargs)
        print(f"[OK] タスク実行成功:")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return True
    except Exception as e:
        print(f"[ERROR] タスク実行失敗: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """メイン関数"""
    print("="*60)
    print("ToolCheck Mini Commander統合テスト")
    print("="*60)
    
    # テストケース
    test_cases = [
        "check tools",
        "env status",
        "check python",
        "detect conflicts"
    ]
    
    results = []
    for test_input in test_cases:
        success = test_command(test_input)
        results.append((test_input, success))
    
    # 結果サマリー
    print(f"\n{'='*60}")
    print("テスト結果サマリー")
    print('='*60)
    for test_input, success in results:
        status = "[OK]" if success else "[FAIL]"
        print(f"{status} {test_input}")
    
    all_passed = all(success for _, success in results)
    if all_passed:
        print("\n[SUCCESS] すべてのテストが成功しました！")
    else:
        print("\n[FAIL] 一部のテストが失敗しました")


if __name__ == "__main__":
    main()











