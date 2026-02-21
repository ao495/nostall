"""ClarifyMini 起動スクリプト"""
import sys
import os
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

try:
    from no_stall.minis.clarify_mini.service import app
    import uvicorn
    
    print("=" * 60)
    print("Starting ClarifyMini on port 8301...")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8301,
        log_level="info"
    )
except Exception as e:
    print(f"Error starting ClarifyMini: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

