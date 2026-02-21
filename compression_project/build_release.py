"""
📦 Flux Pro × NoStall — Release Builder
---------------------------------------
Generates a clean distributable ZIP with version signature and timestamp.
Excludes logs, caches, temp/test files, and sensitive data (.env).
"""

import os
import zipfile
import argparse
from datetime import datetime

# ====== 基本設定 ======
INCLUDE_DIRS = ["flux_pro", "no_stall_ai"]
EXCLUDE_PATTERNS = [
    "__pycache__",
    ".env",
    ".pytest_cache",
    "*.bak",
    "*.log",
    "*.csv",
    "*.png",
    "*.ps1",
    "*.html",
    "temp_",
    "test_",
    "bench",
    "outputs",
    "reports/archive",
]
DIST_DIR = "dist"


def should_exclude(path: str) -> bool:
    """ファイルやディレクトリが除外対象か判定"""
    for pat in EXCLUDE_PATTERNS:
        if pat in path:
            return True
    return False


def build_release(version: str):
    """リリースZIPを作成"""
    os.makedirs(DIST_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d")
    zip_name = f"FluxPro_{version}_{timestamp}.zip"
    zip_path = os.path.join(DIST_DIR, zip_name)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        for base in INCLUDE_DIRS:
            for root, dirs, files in os.walk(base):
                # 除外パターン除去
                if should_exclude(root):
                    continue
                for file in files:
                    fpath = os.path.join(root, file)
                    if should_exclude(fpath):
                        continue
                    arcname = os.path.relpath(fpath, ".")
                    zipf.write(fpath, arcname)

    print(f"[build_release] ✅ Created → {zip_path}")
    print(f"[build_release] Included folders: {INCLUDE_DIRS}")
    print(f"[build_release] Excluded patterns: {len(EXCLUDE_PATTERNS)} rules")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Flux Pro Release Builder")
    parser.add_argument("--version", type=str, required=True, help="Version tag (e.g., v1.0.0-pro)")
    args = parser.parse_args()
    build_release(args.version)
