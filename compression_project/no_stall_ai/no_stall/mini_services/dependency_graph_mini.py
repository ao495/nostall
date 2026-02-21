"""
dependency_graph_mini.py
Dependency Graph Mini Service - FastAPI アプリケーション

ProjectMap Miniのデータを元に、importグラフを可視化する。
"""
from fastapi import FastAPI, HTTPException
from pathlib import Path
import json
import sys

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

app = FastAPI(title="DependencyGraph Mini", version="0.1.0")

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CACHE = PROJECT_ROOT / ".nostall" / "project_map.json"


@app.get("/health")
def health():
    """ヘルスチェックエンドポイント"""
    return {
        "status": "ok",
        "mini": "dependency_graph",
        "cache_exists": CACHE.exists()
    }


@app.get("/graph")
def graph():
    """
    importグラフをGraphViz DOT形式で生成
    
    Returns
    -------
    Dict
        DOT形式のグラフ定義を含む辞書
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

    imports = data.get("imports", {})
    
    # GraphViz DOT形式で生成
    dot_lines = ["digraph G {", "  rankdir=LR;", "  node [shape=box];", ""]
    
    # ノードを追加
    nodes = set()
    for mod, imps in imports.items():
        nodes.add(mod)
        for imp in imps:
            nodes.add(imp)
    
    # エッジを追加
    edges = []
    for mod, imps in imports.items():
        mod_clean = mod.replace("/", "_").replace(".", "_").replace("-", "_")
        for imp in imps:
            imp_clean = imp.replace("/", "_").replace(".", "_").replace("-", "_")
            edges.append((mod_clean, imp_clean))
    
    # DOT形式で出力
    for mod, imps in imports.items():
        mod_clean = mod.replace("/", "_").replace(".", "_").replace("-", "_")
        for imp in imps:
            imp_clean = imp.replace("/", "_").replace(".", "_").replace("-", "_")
            dot_lines.append(f'  "{mod_clean}" -> "{imp_clean}";')
    
    dot_lines.append("}")
    
    dot = "\n".join(dot_lines)
    
    return {
        "status": "ok",
        "dot": dot,
        "stats": {
            "total_modules": len(imports),
            "total_imports": sum(len(imps) for imps in imports.values()),
            "unique_modules": len(nodes)
        }
    }


@app.get("/mermaid")
def mermaid():
    """
    importグラフをMermaid形式で生成
    
    Returns
    -------
    Dict
        Mermaid形式のグラフ定義を含む辞書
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

    imports = data.get("imports", {})
    
    # Mermaid形式で生成
    mermaid_lines = ["graph LR"]
    
    for mod, imps in imports.items():
        mod_clean = mod.replace("/", "_").replace(".", "_").replace("-", "_")
        for imp in imps:
            imp_clean = imp.replace("/", "_").replace(".", "_").replace("-", "_")
            mermaid_lines.append(f'  {mod_clean} --> {imp_clean}')
    
    mermaid = "\n".join(mermaid_lines)
    
    return {
        "status": "ok",
        "mermaid": mermaid,
        "stats": {
            "total_modules": len(imports),
            "total_imports": sum(len(imps) for imps in imports.values())
        }
    }


@app.get("/")
def root():
    """ルートエンドポイント"""
    return {
        "service": "Dependency Graph Mini Service",
        "version": "0.1.0",
        "endpoints": {
            "health": "/health",
            "graph": "/graph (GET) - GraphViz DOT形式",
            "mermaid": "/mermaid (GET) - Mermaid形式"
        }
    }


if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("Dependency Graph Mini Service を起動します...")
    print(f"Project Root: {PROJECT_ROOT}")
    print(f"Cache Path: {CACHE}")
    print(f"Port: 8304")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8304,
        log_level="info"
    )













