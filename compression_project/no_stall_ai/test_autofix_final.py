"""
test_autofix_final.py
AutoFix Mini 最終テスト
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

print("="*60)
print("AutoFix Mini 最終テスト")
print("="*60)

# テストコマンド
test_commands = [
    "diagnose conflicts",
    "plan conflicts",
    "autofix"
]

for cmd in test_commands:
    print(f"\nコマンド: {cmd}")
    intent = dispatch_task(cmd)
    
    if intent:
        print(f"  検出された意図: mini={intent.get('mini')}, task={intent.get('task')}")
        
        mini_class = get_mini_class(intent.get('mini'))
        if mini_class:
            mini_instance = mini_class()
            kwargs = {k: v for k, v in intent.items() if k not in ('mini', 'task')}
            result = mini_instance.handle_task_commander(intent.get('task'), **kwargs)
            print(f"  実行結果: status={result.get('status')}")
            
            result_data = result.get('result', {})
            if isinstance(result_data, dict):
                if 'count' in result_data:
                    print(f"    競合数: {result_data['count']}")
                if 'original_count' in result_data:
                    print(f"    元のパス数: {result_data['original_count']}")
                    print(f"    修復後のパス数: {result_data['cleaned_count']}")
                    print(f"    削除される競合ディレクトリ数: {len(result_data.get('removed_conflict_dirs', []))}")
        else:
            print(f"  [ERROR] Miniクラスが見つかりません: {intent.get('mini')}")
    else:
        print(f"  [ERROR] 意図が検出されませんでした")

print("\n" + "="*60)
print("テスト完了")
print("="*60)











