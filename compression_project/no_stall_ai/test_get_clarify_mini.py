"""get_clarify_mini() のテスト"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

# service.py をインポート
from no_stall.minis.clarify_mini.service import get_clarify_mini

print("Testing get_clarify_mini()...")
try:
    instance = get_clarify_mini()
    print(f"SUCCESS: Instance created: {instance.mini_id}")
    print(f"Type: {type(instance)}")
except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()

