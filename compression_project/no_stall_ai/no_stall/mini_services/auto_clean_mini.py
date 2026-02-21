"""
auto_clean_mini.py
Auto Clean Mini Service - FastAPI アプリケーション

ProjectMap Miniのデータを元に、重複ファイルやオーファンファイルを自動整理する。
"""
from fastapi import FastAPI, HTTPException
from pathlib import Path
import shutil
import json
import sys
from typing import Dict, Any

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

app = FastAPI(title="AutoClean Mini", version="0.1.0")

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CACHE = PROJECT_ROOT / ".nostall" / "project_map.json"

# 整理先ディレクトリ
DUPLICATES_DIR = PROJECT_ROOT / ".nostall" / "duplicates"
ORPHANS_DIR = PROJECT_ROOT / ".nostall" / "orphans"
BACKUPS_DIR = PROJECT_ROOT / ".nostall" / "_backup"


@app.get("/health")
def health():
    """ヘルスチェックエンドポイント"""
    return {
        "status": "ok",
        "mini": "auto_clean",
        "cache_exists": CACHE.exists()
    }


@app.post("/clean")
def clean(dry_run: bool = True) -> Dict[str, Any]:
    """
    重複ファイルとオーファンファイルを自動整理
    
    Parameters
    ----------
    dry_run : bool
        Trueの場合は実際には移動せず、移動予定のファイル一覧を返す
    
    Returns
    -------
    Dict
        整理結果のサマリー
    """
    if not CACHE.exists():
        raise HTTPException(
            status_code=404,
            detail="project_map.json not found. Run ProjectMap /scan first."
        )

    try:
        with CACHE.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to read project_map.json: {e}"
        )

    s = data["summary"]
    duph = s.get("duplicates_by_hash", {})
    orph = s.get("orphan_py", [])
    dupn = s.get("duplicates_by_name", {})

    # フォルダ作成
    if not dry_run:
        DUPLICATES_DIR.mkdir(parents=True, exist_ok=True)
        ORPHANS_DIR.mkdir(parents=True, exist_ok=True)
        BACKUPS_DIR.mkdir(parents=True, exist_ok=True)

    moved_duplicates = []
    moved_orphans = []
    moved_backups = []

    # 重複内容ファイルを退避（1つ残して残りは隔離）
    for hash_val, paths in duph.items():
        if len(paths) <= 1:
            continue
        
        # 最初のファイルを残し、残りを移動
        for p in paths[1:]:
            src = PROJECT_ROOT / p
            if src.exists():
                if dry_run:
                    moved_duplicates.append(str(p))
                else:
                    dst = DUPLICATES_DIR / Path(p).name
                    # 同名ファイルが既にある場合は番号を付ける
                    counter = 1
                    original_dst = dst
                    while dst.exists():
                        stem = original_dst.stem
                        suffix = original_dst.suffix
                        dst = DUPLICATES_DIR / f"{stem}_{counter}{suffix}"
                        counter += 1
                    try:
                        shutil.move(str(src), str(dst))
                        moved_duplicates.append(str(p))
                    except Exception as e:
                        print(f"[AutoClean] Failed to move {src}: {e}")

    # オーファンを退避
    for p in orph:
        src = PROJECT_ROOT / p
        if src.exists():
            if dry_run:
                moved_orphans.append(str(p))
            else:
                dst = ORPHANS_DIR / Path(p).name
                # 同名ファイルが既にある場合は番号を付ける
                counter = 1
                original_dst = dst
                while dst.exists():
                    stem = original_dst.stem
                    suffix = original_dst.suffix
                    dst = ORPHANS_DIR / f"{stem}_{counter}{suffix}"
                    counter += 1
                try:
                    shutil.move(str(src), str(dst))
                    moved_orphans.append(str(p))
                except Exception as e:
                    print(f"[AutoClean] Failed to move {src}: {e}")

    # 同名ファイルをバックアップ（最初以外）
    for name, paths in dupn.items():
        if len(paths) <= 1:
            continue
        
        # 最初のファイルを残し、残りをバックアップ
        for p in paths[1:]:
            src = PROJECT_ROOT / p
            if src.exists():
                if dry_run:
                    moved_backups.append(str(p))
                else:
                    dst = BACKUPS_DIR / Path(p).name
                    # 同名ファイルが既にある場合は番号を付ける
                    counter = 1
                    original_dst = dst
                    while dst.exists():
                        stem = original_dst.stem
                        suffix = original_dst.suffix
                        dst = BACKUPS_DIR / f"{stem}_{counter}{suffix}"
                        counter += 1
                    try:
                        shutil.move(str(src), str(dst))
                        moved_backups.append(str(p))
                    except Exception as e:
                        print(f"[AutoClean] Failed to move {src}: {e}")

    return {
        "status": "ok",
        "dry_run": dry_run,
        "duplicates_moved": len(moved_duplicates),
        "orphans_moved": len(moved_orphans),
        "backups_moved": len(moved_backups),
        "moved_duplicates": moved_duplicates[:20],  # 最大20件
        "moved_orphans": moved_orphans[:20],
        "moved_backups": moved_backups[:20],
        "summary": {
            "total_duplicate_groups": len(duph),
            "total_orphans": len(orph),
            "total_duplicate_names": len(dupn)
        }
    }


@app.get("/")
def root():
    """ルートエンドポイント"""
    return {
        "service": "Auto Clean Mini Service",
        "version": "0.1.0",
        "endpoints": {
            "health": "/health",
            "clean": "/clean (POST) - dry_run=trueで予行演習"
        },
        "warning": "Auto clean機能はファイルを移動します。必ずdry_run=trueで確認してから実行してください。"
    }


if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("Auto Clean Mini Service を起動します...")
    print(f"Project Root: {PROJECT_ROOT}")
    print(f"Cache Path: {CACHE}")
    print(f"Port: 8305")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8305,
        log_level="info"
    )













