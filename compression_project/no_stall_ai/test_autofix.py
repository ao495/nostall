"""
test_autofix.py
AutoFix Mini テストスクリプト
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
    from no_stall_ai.no_stall.mini_services.autofix_mini import AutoFixMini
    from no_stall_ai.no_stall.commander.dispatcher import dispatch_task
    from no_stall_ai.no_stall.commander.router import get_mini_class
except ImportError as e:
    print(f"[ERROR] インポートエラー: {e}")
    sys.exit(1)

print("="*60)
print("AutoFix Mini テスト")
print("="*60)

# AutoFix Mini をテスト
mini = AutoFixMini()

# テスト1: 競合診断
print("\n[テスト1] 競合診断")
diagnose_result = mini.diagnose_conflicts()
print(f"競合数: {diagnose_result.get('count', 0)}")
if diagnose_result.get('conflicts'):
    print("競合ツール（最初の3個）:")
    for conflict in diagnose_result['conflicts'][:3]:
        tool = conflict.get('tool', 'unknown')
        conflicts_count = len(conflict.get('conflicts', []))
        print(f"  - {tool}: {conflicts_count} 個の衝突")

# テスト2: 修正案生成
print("\n[テスト2] 修正案生成（dry-run）")
plan = mini.build_fix_plan(mode="safe")
print(f"元のパス数: {plan.get('original_count', 0)}")
print(f"修復後のパス数: {plan.get('cleaned_count', 0)}")
removed = plan.get('removed_conflict_dirs', [])
print(f"削除される競合ディレクトリ数: {len(removed)}")
if removed:
    print("削除されるディレクトリ（最初の3個）:")
    for dir_path in removed[:3]:
        print(f"  - {dir_path}")

# テスト3: Commander統合
print("\n[テスト3] Commander統合テスト")
test_commands = [
    "diagnose conflicts",
    "plan conflicts",
    "autofix"
]

for cmd in test_commands:
    intent = dispatch_task(cmd)
    if intent:
        print(f"\nコマンド: {cmd}")
        print(f"  検出された意図: {intent}")
        
        mini_class = get_mini_class(intent.get('mini'))
        if mini_class:
            mini_instance = mini_class()
            kwargs = {k: v for k, v in intent.items() if k not in ('mini', 'task')}
            result = mini_instance.handle_task_commander(intent.get('task'), **kwargs)
            print(f"  実行結果: status={result.get('status')}")
            if result.get('result'):
                result_data = result['result']
                if isinstance(result_data, dict):
                    if 'count' in result_data:
                        print(f"    競合数: {result_data['count']}")
                    if 'original_count' in result_data:
                        print(f"    元のパス数: {result_data['original_count']}")
                        print(f"    修復後のパス数: {result_data['cleaned_count']}")

print("\n" + "="*60)
print("テスト完了")
print("="*60)











