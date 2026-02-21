# scripts/generate_dashboard_report.py
"""
HTMLレポート生成用スクリプト
"""
from __future__ import annotations

import sys
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from no_stall_ai.no_stall.dashboard.html_reporter import generate_html_report


if __name__ == "__main__":
    out = generate_html_report()
    print(f"[Dashboard] HTML report generated at: {out}")
    
    # Windows なら自動でブラウザで開く
    try:
        import webbrowser
        webbrowser.open(out.as_uri())
        print("[Dashboard] Opening report in browser...")
    except Exception as e:
        print(f"[Dashboard] Failed to open browser: {e}")
        print(f"[Dashboard] Please open manually: file:///{out.absolute()}")














