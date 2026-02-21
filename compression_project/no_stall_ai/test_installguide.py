"""
test_installguide.py
InstallGuide Mini テストスクリプト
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
    from no_stall_ai.no_stall.mini_services.installguide_mini import InstallGuideMini
    from no_stall_ai.no_stall.commander.dispatcher import dispatch_task
    from no_stall_ai.no_stall.commander.router import get_mini_class
except ImportError as e:
    print(f"[ERROR] インポートエラー: {e}")
    sys.exit(1)

# InstallGuide Mini をテスト
mini = InstallGuideMini()

print("="*60)
print("InstallGuide Mini テスト")
print("="*60)

# 利用可能なパッケージマネージャーを確認
available = mini.get_available_managers()
print(f"\n利用可能なパッケージマネージャー: {available}")

# 自動インストール手順生成をテスト
print("\n[テスト1] 自動インストール手順生成（ToolCheck Mini連携）")
result = mini.handle_task_commander('auto')
if result.get('status') == 'ok':
    missing_tools = result['result'].get('missing_tools', [])
    print(f"欠落ツール: {missing_tools}")
    if missing_tools:
        guides = result['result'].get('guides', {})
        print(f"\n生成されたインストール手順:")
        for tool_name in missing_tools[:3]:  # 最初の3個
            guide = guides.get(tool_name, {})
            recommended = guide.get('recommended', 'unknown')
            print(f"  - {tool_name}: 推奨方法={recommended}")
else:
    print(f"エラー: {result.get('error', 'Unknown error')}")

# 特定ツールのインストール手順をテスト
print("\n[テスト2] 特定ツールのインストール手順生成")
guide_result = mini.handle_task_commander('guide', tool='ngrok')
if guide_result.get('status') == 'ok':
    guide = guide_result['result']
    print(f"ツール: {guide.get('tool')}")
    print(f"推奨方法: {guide.get('recommended')}")
    print(f"利用可能な手順数: {len(guide.get('commands', []))}")

# Commander統合テスト
print("\n[テスト3] Commander統合テスト")
test_commands = [
    "install guide",
    "install guide ngrok"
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

print("\n" + "="*60)
print("テスト完了")
print("="*60)











