"""Commander 起動スクリプト - エラーログ確認用"""
import sys
import traceback
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

print("=" * 60)
print("Commander Startup Test")
print("=" * 60)

try:
    print("\n[Step 1] Importing Commander...")
    from no_stall.commander import app, _zero_token_router, ZERO_TOKEN_AVAILABLE
    print(f"  [OK] Commander imported")
    print(f"  ZERO_TOKEN_AVAILABLE: {ZERO_TOKEN_AVAILABLE}")
    print(f"  _zero_token_router: {_zero_token_router is not None}")
    
    print("\n[Step 2] FastAPI app check...")
    print(f"  App type: {type(app)}")
    print(f"  App title: {app.title}")
    
    print("\n[SUCCESS] Commander is ready to start!")
    print("=" * 60)
    print("Start command:")
    print("python -m uvicorn no_stall.commander:app --host 127.0.0.1 --port 8200")
    print("=" * 60)
    
except Exception as e:
    print(f"\n[FAIL] Error: {e}")
    traceback.print_exc()
    sys.exit(1)




