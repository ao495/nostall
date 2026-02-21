"""
project_map_mini.py
ProjectMap Mini Service - FastAPI アプリケーション

プロジェクト全体のファイル構造をスキャンし、マップを生成・提供するMiniサービス。
重複ファイル、オーファンファイル、import関係などを検出する。
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Optional
from pathlib import Path
import os
import json
import time
import hashlib
import sys

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))


class ScanRequest(BaseModel):
    force: bool = False


class FindRequest(BaseModel):
    name: str
    ext: Optional[str] = None


app = FastAPI(title="ProjectMap Mini", version="0.1.0")

# 👇 プロジェクトルート
# 必要に応じて環境変数 PROJECT_ROOT で上書きできるようにしておく
PROJECT_ROOT = Path(os.environ.get("PROJECT_ROOT", str(BASE)))

# .nostall/project_map.json にキャッシュ
CACHE_PATH = PROJECT_ROOT / ".nostall" / "project_map.json"
CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)


def hash_file(path: Path, block_size: int = 65536) -> str:
    """内容が同じファイルを見つけるためのハッシュ"""
    h = hashlib.sha1()
    try:
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(block_size), b""):
                h.update(chunk)
    except Exception:
        pass
    return h.hexdigest()


def build_project_map() -> Dict:
    """ディレクトリ全体をスキャンして project_map 構造を作る"""
    files = []
    dirs = []
    py_modules: Dict[str, str] = {}
    imports: Dict[str, List[str]] = {}

    print(f"[ProjectMap] Scanning project root: {PROJECT_ROOT}")
    
    for p in PROJECT_ROOT.rglob("*"):
        # .git, __pycache__, .nostall などはスキップ
        if any(skip in p.parts for skip in [".git", "__pycache__", ".nostall", "node_modules", ".venv", "venv"]):
            continue
            
        try:
            rel = p.relative_to(PROJECT_ROOT).as_posix()
        except ValueError:
            continue

        if p.is_dir():
            dirs.append(rel)
            continue

        try:
            stat = p.stat()
            info = {
                "path": rel,
                "size": stat.st_size,
                "mtime": stat.st_mtime,
                "ext": p.suffix.lower(),
            }
            files.append(info)

            # Pythonファイルなら簡易 import 解析
            if p.suffix == ".py":
                module_name = rel.replace("/", ".").rsplit(".py", 1)[0]
                py_modules[module_name] = rel
                try:
                    text = p.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    text = ""
                imported: List[str] = []
                for line in text.splitlines():
                    line = line.strip()
                    if line.startswith("import "):
                        parts = line.split()
                        if len(parts) >= 2:
                            imported.append(parts[1].split(",")[0].split(".")[0])
                    elif line.startswith("from "):
                        parts = line.split()
                        if len(parts) >= 4 and parts[0] == "from" and parts[2] == "import":
                            imported.append(parts[1].split(".")[0])
                imports[rel] = imported
        except Exception as e:
            # アクセス権限エラーなどはスキップ
            continue

    # ---------- 重複検出（ファイル名 & 内容ハッシュ） ----------
    by_name: Dict[str, List[str]] = {}
    for f in files:
        filename = f["path"].split("/")[-1]
        by_name.setdefault(filename, []).append(f["path"])
    duplicate_names = {name: paths for name, paths in by_name.items() if len(paths) > 1}

    by_hash: Dict[str, List[str]] = {}
    print("[ProjectMap] Computing file hashes for duplicate detection...")
    hash_count = 0
    for f in files:
        p = PROJECT_ROOT / f["path"]
        # 5MBより小さいものだけハッシュ（重いと嫌なので）
        if p.is_file() and p.stat().st_size <= 5 * 1024 * 1024:
            h = hash_file(p)
            by_hash.setdefault(h, []).append(f["path"])
            hash_count += 1
            if hash_count % 100 == 0:
                print(f"[ProjectMap] Processed {hash_count} files...")
    
    duplicate_hashes = {h: paths for h, paths in by_hash.items() if len(paths) > 1}

    # ---------- オーファン候補の .py （どこからも import されてない） ----------
    imported_set = set()
    for _, imps in imports.items():
        imported_set.update(imps)

    orphan_py: List[str] = []
    for module, rel in py_modules.items():
        short = module.split(".")[-1]
        # __init__.py や main ファイルは除外
        if short in ["__init__", "__main__"]:
            continue
        if module not in imported_set and short not in imported_set:
            # さらに、他のファイルから直接参照されていないか確認
            is_referenced = False
            for other_rel, other_imports in imports.items():
                if rel in other_imports or short in other_imports:
                    is_referenced = True
                    break
            if not is_referenced:
                orphan_py.append(rel)

    now = time.time()
    summary = {
        "root": str(PROJECT_ROOT),
        "generated_at": now,
        "files_count": len(files),
        "dirs_count": len(dirs),
        "duplicates_by_name": duplicate_names,
        "duplicates_by_hash": duplicate_hashes,
        "orphan_py": orphan_py,
    }

    data = {
        "summary": summary,
        "files": files,
        "dirs": dirs,
        "imports": imports,
    }
    
    print(f"[ProjectMap] Scan complete: {len(files)} files, {len(dirs)} dirs")
    return data


def load_cache() -> Optional[Dict]:
    if not CACHE_PATH.exists():
        return None
    try:
        with CACHE_PATH.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def save_cache(data: Dict) -> None:
    try:
        with CACHE_PATH.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"[ProjectMap] Cache saved to {CACHE_PATH}")
    except Exception as e:
        print(f"[ProjectMap] Failed to save cache: {e}")


@app.get("/health")
def health():
    """ヘルスチェックエンドポイント"""
    return {
        "status": "ok",
        "mini": "project_map",
        "root": str(PROJECT_ROOT),
        "cache_exists": CACHE_PATH.exists()
    }


@app.post("/scan")
def scan(req: ScanRequest):
    """
    プロジェクト全体をスキャンしてマップを生成
    
    Parameters
    ----------
    req : ScanRequest
        force: キャッシュを無視してフルスキャンするか
    """
    if not PROJECT_ROOT.exists():
        raise HTTPException(
            status_code=500,
            detail=f"PROJECT_ROOT not found: {PROJECT_ROOT}"
        )

    cache = load_cache()
    if cache and not req.force:
        return {
            "status": "ok",
            "cached": True,
            "summary": cache.get("summary", {})
        }

    data = build_project_map()
    save_cache(data)
    return {
        "status": "ok",
        "cached": False,
        "summary": data["summary"]
    }


@app.get("/map")
def get_map():
    """
    プロジェクトマップ全体を取得
    
    Returns
    -------
    Dict
        project_map.json の内容全体
    """
    cache = load_cache()
    if not cache:
        raise HTTPException(
            status_code=404,
            detail="No project_map.json cache. Run /scan first."
        )
    return cache


@app.post("/find")
def find(req: FindRequest):
    """
    ファイル名で検索
    
    Parameters
    ----------
    req : FindRequest
        name: 検索するファイル名（部分一致）
        ext: 拡張子フィルタ（オプション）
    
    Returns
    -------
    Dict
        検索結果のリスト
    """
    cache = load_cache()
    if not cache:
        raise HTTPException(
            status_code=404,
            detail="No project_map.json cache. Run /scan first."
        )

    name = req.name.lower()
    ext = req.ext.lower() if req.ext else None

    hits = []
    for f in cache.get("files", []):
        fname = f["path"].split("/")[-1].lower()
        if name in fname:
            if ext and not fname.endswith(ext):
                continue
            hits.append(f)

    return {
        "status": "ok",
        "count": len(hits),
        "results": hits
    }


@app.get("/recommendations")
def recommendations():
    """
    リファクタ候補のレコメンドを取得
    
    Returns
    -------
    Dict
        オーファンファイル、重複ファイルなどの推奨事項
    """
    cache = load_cache()
    if not cache:
        raise HTTPException(
            status_code=404,
            detail="No project_map.json cache. Run /scan first."
        )
    
    summary = cache.get("summary", {})
    recs = []

    orphan_py = summary.get("orphan_py", [])
    if orphan_py:
        recs.append({
            "type": "orphan_py",
            "message": "どこからもimportされていない Python ファイルがあります。整理・統合・削除候補かもしれません。",
            "paths": orphan_py[:50],
        })

    dup_name = summary.get("duplicates_by_name", {})
    if dup_name:
        recs.append({
            "type": "duplicate_names",
            "message": "同名のファイルが複数存在します。バックアップやコピーの整理を検討してください。",
            "items": list(dup_name.items())[:50],
        })

    dup_hash = summary.get("duplicates_by_hash", {})
    if dup_hash:
        recs.append({
            "type": "duplicate_contents",
            "message": "内容が同一と思われるファイルがあります。片側を削除・統合できる可能性があります。",
            "items": list(dup_hash.items())[:50],
        })

    return {
        "status": "ok",
        "recommendations": recs,
        "summary": summary
    }


@app.get("/")
def root():
    """ルートエンドポイント"""
    return {
        "service": "ProjectMap Mini Service",
        "version": "0.1.0",
        "endpoints": {
            "health": "/health",
            "scan": "/scan (POST)",
            "map": "/map (GET)",
            "find": "/find (POST)",
            "recommendations": "/recommendations (GET)"
        }
    }


if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("ProjectMap Mini Service を起動します...")
    print(f"Project Root: {PROJECT_ROOT}")
    print(f"Cache Path: {CACHE_PATH}")
    print(f"Port: 8302")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8302,
        log_level="info"
    )













