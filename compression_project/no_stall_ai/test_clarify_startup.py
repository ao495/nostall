"""ClarifyMini 起動テスト - エラーログ確認用"""
import sys
import traceback
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

print("=" * 60)
print("ClarifyMini Startup Test")
print("=" * 60)

# Step 1: 基本インポート
print("\n[Step 1] Testing basic imports...")
try:
    from no_stall.minis.clarify_mini.clarify_core import ClarifyMini
    print("  [OK] ClarifyMini import successful")
except Exception as e:
    print(f"  [FAIL] ClarifyMini import failed: {e}")
    traceback.print_exc()
    sys.exit(1)

# Step 2: service.py のインポート
print("\n[Step 2] Testing service.py import...")
try:
    from no_stall.minis.clarify_mini.service import app, MINI_ID, MINI_PORT
    print(f"  [OK] service.py import successful")
    print(f"  MINI_ID: {MINI_ID}")
    print(f"  MINI_PORT: {MINI_PORT}")
except Exception as e:
    print(f"  [FAIL] service.py import failed: {e}")
    traceback.print_exc()
    sys.exit(1)

# Step 3: Zero-Token 型のインポート
print("\n[Step 3] Testing Zero-Token types...")
try:
    from no_stall.zero_token_types import ZeroTokenRequest, ZeroTokenResponse
    print("  [OK] Zero-Token types import successful")
except Exception as e:
    print(f"  [FAIL] Zero-Token types import failed: {e}")
    traceback.print_exc()
    sys.exit(1)

# Step 4: FastAPI アプリの初期化確認
print("\n[Step 4] Testing FastAPI app initialization...")
try:
    print(f"  App type: {type(app)}")
    print(f"  App title: {app.title}")
    print("  [OK] FastAPI app initialized")
except Exception as e:
    print(f"  [FAIL] FastAPI app initialization failed: {e}")
    traceback.print_exc()
    sys.exit(1)

# Step 5: ClarifyMini インスタンス作成
print("\n[Step 5] Testing ClarifyMini instance creation...")
try:
    clarify_mini = ClarifyMini(
        mini_id="test_clarify_mini",
        heartbeat_interval=5,
        hub_api_url="http://127.0.0.1:8100",
        skill="clarify"
    )
    print("  [OK] ClarifyMini instance created")
except Exception as e:
    print(f"  [FAIL] ClarifyMini instance creation failed: {e}")
    traceback.print_exc()
    sys.exit(1)

# Step 6: Zero-Token リクエストのテスト
print("\n[Step 6] Testing Zero-Token request handling...")
try:
    from no_stall.zero_token_types import ZeroTokenRequest, ZeroTokenResponse
    
    test_request = ZeroTokenRequest(
        op="clarify",
        intent="create_mini",
        args={"text": "TestMiniを作りたい。ポートは9001"},
        mode="zero_token"
    )
    print(f"  [OK] Zero-Token request created: {test_request.op}")
except Exception as e:
    print(f"  [FAIL] Zero-Token request creation failed: {e}")
    traceback.print_exc()
    sys.exit(1)

print("\n" + "=" * 60)
print("[SUCCESS] All startup checks passed!")
print("ClarifyMini is ready to start with uvicorn.")
print("=" * 60)

