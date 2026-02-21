"""ClarifyMini のインポートテスト"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

try:
    from no_stall.minis.clarify_mini.clarify_core import ClarifyMini
    print("[OK] ClarifyMini import successful")
except Exception as e:
    print(f"[FAIL] ClarifyMini import failed: {e}")
    import traceback
    traceback.print_exc()

try:
    from no_stall.minis.clarify_mini.service import app, MINI_ID, MINI_PORT
    print(f"[OK] service.py import successful")
    print(f"  MINI_ID: {MINI_ID}")
    print(f"  MINI_PORT: {MINI_PORT}")
except Exception as e:
    print(f"[FAIL] service.py import failed: {e}")
    import traceback
    traceback.print_exc()

