"""
test_toolcheck.py
ToolCheck Mini テストスクリプト
"""
import sys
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
    from no_stall_ai.no_stall.mini_services.toolcheck_mini import ToolCheckMini
except ImportError as e:
    print(f"[ERROR] インポートエラー: {e}")
    sys.exit(1)

mini = ToolCheckMini()
result = mini.check_all_tools()

print(f"Total: {result['summary']['total']}")
print(f"OK: {result['summary']['ok']}")
print(f"Missing: {result['summary']['missing']}")
print(f"Conflicts: {result['summary']['conflicts']}")

if result['missing']:
    print("\n見つからないツール:")
    for tool in result['missing']:
        print(f"  - {tool}")

if result['conflicts']:
    print("\n衝突ツール:")
    for conflict in result['conflicts']:
        print(f"  - {conflict['tool']}: {len(conflict.get('conflicts', []))} 個の衝突")











