"""ClarifyMini 直接起動テスト - エラーをファイルに出力"""
import sys
import traceback
from pathlib import Path

# エラー出力をファイルにリダイレクト
error_log = Path(__file__).parent / "clarify_startup_error.log"
with open(error_log, "w", encoding="utf-8") as f:
    sys.stderr = f
    sys.stdout = f
    
    print("=" * 60)
    print("ClarifyMini Startup Test - Direct Import")
    print("=" * 60)
    
    # プロジェクトルートをパスに追加
    BASE = Path(__file__).resolve().parent
    if str(BASE) not in sys.path:
        sys.path.insert(0, str(BASE))
    
    print(f"\nPython path: {sys.path[:3]}")
    
    # Step 1: Zero-Token types
    print("\n[Step 1] Importing Zero-Token types...")
    try:
        from no_stall.zero_token_types import ZeroTokenRequest, ZeroTokenResponse
        print("  [OK] Zero-Token types imported")
    except Exception as e:
        print(f"  [FAIL] Zero-Token types: {e}")
        traceback.print_exc(file=f)
    
    # Step 2: ClarifyCore
    print("\n[Step 2] Importing ClarifyCore...")
    try:
        from no_stall.minis.clarify_mini.clarify_core import ClarifyMini
        print("  [OK] ClarifyCore imported")
    except Exception as e:
        print(f"  [FAIL] ClarifyCore: {e}")
        traceback.print_exc(file=f)
    
    # Step 3: service.py (これが問題の可能性が高い)
    print("\n[Step 3] Importing service.py...")
    try:
        # モジュールとしてインポート
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "clarify_service",
            BASE / "no_stall" / "minis" / "clarify_mini" / "service.py"
        )
        if spec is None or spec.loader is None:
            print("  [FAIL] Could not create spec")
        else:
            module = importlib.util.module_from_spec(spec)
            sys.modules["clarify_service"] = module
            spec.loader.exec_module(module)
            print("  [OK] service.py imported as module")
    except Exception as e:
        print(f"  [FAIL] service.py import: {e}")
        traceback.print_exc(file=f)
    
    # Step 4: FastAPI app
    print("\n[Step 4] Getting FastAPI app...")
    try:
        from no_stall.minis.clarify_mini.service import app
        print(f"  [OK] FastAPI app: {type(app)}")
    except Exception as e:
        print(f"  [FAIL] FastAPI app: {e}")
        traceback.print_exc(file=f)
    
    print("\n" + "=" * 60)
    print("Test completed. Check clarify_startup_error.log for details.")
    print("=" * 60)

print(f"\nError log written to: {error_log}")
print("Please check the log file for detailed error information.")

