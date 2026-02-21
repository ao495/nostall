"""
ecosystem_report_mini.py
Ecosystem Report Mini Service - FastAPI アプリケーション

ProjectMap Miniのデータを元に、プロジェクト全体の健康状態をMarkdownレポートで生成する。
"""
from fastapi import FastAPI, HTTPException
from pathlib import Path
import json
import time
import sys

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

app = FastAPI(title="EcosystemReport Mini", version="0.1.0")

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CACHE = PROJECT_ROOT / ".nostall" / "project_map.json"


@app.get("/health")
def health():
    """ヘルスチェックエンドポイント"""
    return {
        "status": "ok",
        "mini": "ecosystem_report",
        "cache_exists": CACHE.exists()
    }


@app.get("/report")
def report():
    """
    生態系レポートを生成
    
    Returns
    -------
    Dict
        Markdown形式のレポートを含む辞書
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
    ts = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(s.get("generated_at", time.time())))

    md = f"""# 🧠 NoStall Ecosystem Report

生成日時: **{ts}**

## 📦 プロジェクト規模

- ファイル数: **{s['files_count']}**
- ディレクトリ数: **{s['dirs_count']}**
- Pythonファイル: **{len([f for f in data.get('files', []) if f.get('ext') == '.py'])}**

## ⚠️ 問題候補

- オーファン .py: **{len(s['orphan_py'])}**
- 同名ファイル: **{len(s['duplicates_by_name'])}**
- 同一内容ファイル: **{len(s['duplicates_by_hash'])}**

## 🧩 健康スコア（暫定）

"""

    orphan = len(s["orphan_py"])
    dupn = len(s["duplicates_by_name"])
    duph = len(s["duplicates_by_hash"])
    total_files = s["files_count"]

    # 健康スコア計算（100点満点）
    # オーファン: 1件あたり0.1点減点
    # 同名重複: 1件あたり0.2点減点
    # 内容重複: 1件あたり0.2点減点
    score = 100.0
    score -= orphan * 0.1
    score -= dupn * 0.2
    score -= duph * 0.2
    score = max(5.0, min(100.0, score))

    md += f"- 健康スコア: **{score:.1f} / 100**\n\n"

    # オーファン例
    md += "## 🔍 オーファン例 (最大10件)\n\n"
    for p in s["orphan_py"][:10]:
        md += f"- `{p}`\n"
    md += "\n"

    # 重複ファイル名例
    if dupn > 0:
        md += "## 📋 同名ファイル例 (最大5件)\n\n"
        for name, paths in list(s["duplicates_by_name"].items())[:5]:
            md += f"- **{name}** ({len(paths)}件):\n"
            for path in paths[:3]:
                md += f"  - `{path}`\n"
        md += "\n"

    # 同一内容ファイル例
    if duph > 0:
        md += "## 🔄 同一内容ファイル例 (最大5件)\n\n"
        for hash_val, paths in list(s["duplicates_by_hash"].items())[:5]:
            md += f"- **{len(paths)}件の同一ファイル**:\n"
            for path in paths[:3]:
                md += f"  - `{path}`\n"
        md += "\n"

    # 統計情報
    md += "## 📊 統計情報\n\n"
    md += f"- オーファン率: {orphan / max(total_files, 1) * 100:.1f}%\n"
    md += f"- 重複率: {(dupn + duph) / max(total_files, 1) * 100:.1f}%\n"
    md += "\n"

    return {
        "status": "ok",
        "report_markdown": md,
        "summary": {
            "health_score": score,
            "orphan_count": orphan,
            "duplicate_name_count": dupn,
            "duplicate_hash_count": duph,
            "total_files": total_files
        }
    }


@app.get("/")
def root():
    """ルートエンドポイント"""
    return {
        "service": "Ecosystem Report Mini Service",
        "version": "0.1.0",
        "endpoints": {
            "health": "/health",
            "report": "/report (GET)"
        }
    }


if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("Ecosystem Report Mini Service を起動します...")
    print(f"Project Root: {PROJECT_ROOT}")
    print(f"Cache Path: {CACHE}")
    print(f"Port: 8303")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8303,
        log_level="info"
    )













