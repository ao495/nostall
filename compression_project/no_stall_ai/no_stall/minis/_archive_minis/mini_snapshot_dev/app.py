"""
app.py
DevSnapshotMini - FastAPIエンドポイント
"""
import sys
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[4]  # mini_snapshot_dev/ -> minis/ -> no_stall/ -> no_stall_ai/ -> compression_project/
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional
import json

from .snapshot_core import SnapshotCollector
from .template_renderer import render_snapshot_markdown

app = FastAPI(title="DevSnapshotMini", version="1.0.0")


class SnapshotRequest(BaseModel):
    """スナップショット生成リクエスト"""
    world_state: Optional[dict] = None
    additional_will: Optional[list] = None


@app.post("/snapshot_dev/run")
async def snapshot_run(req: Optional[SnapshotRequest] = None):
    """
    スナップショットを生成して保存
    
    Parameters
    ----------
    req : Optional[SnapshotRequest]
        リクエスト（オプション）
        
    Returns
    -------
    dict
        スナップショット生成結果
    """
    try:
        collector = SnapshotCollector()
        
        # スナップショットを生成
        snapshot = collector.generate_snapshot()
        
        # リクエストでworld_stateが指定されている場合は上書き
        if req is not None and req.world_state:
            snapshot["world_state"].update(req.world_state)
        
        # リクエストでadditional_willが指定されている場合は追加
        if req is not None and req.additional_will:
            snapshot["next_will"].extend(req.additional_will)
        
        # スナップショットを保存
        saved_paths = collector.save_snapshot(snapshot)
        
        # Markdownファイルを生成
        md_path = collector.output_dir / f"snapshot_{snapshot['timestamp_readable']}.md"
        md_content = render_snapshot_markdown(snapshot)
        with md_path.open("w", encoding="utf-8") as f:
            f.write(md_content)
        
        # 最新版のMarkdownも保存
        last_md_path = collector.output_dir / "last_snapshot.md"
        with last_md_path.open("w", encoding="utf-8") as f:
            f.write(md_content)
        
        saved_paths["markdown"] = str(md_path.relative_to(collector.base_dir))
        saved_paths["last_markdown"] = str(last_md_path.relative_to(collector.base_dir))
        
        # サマリーを生成
        progress = snapshot["progress"]
        evolution = progress.get("evolution", {})
        
        summary = {
            "phase": snapshot["world_state"].get("phase", "unknown"),
            "scope": snapshot["world_state"].get("scope", "unknown"),
            "elite_count": evolution.get("elite_count", 0),
            "retired_count": evolution.get("retired_count", 0),
            "next_step": snapshot["next_will"][0] if snapshot["next_will"] else "None"
        }
        
        return {
            "status": "ok",
            "saved_to": saved_paths["json"],
            "summary": summary,
            "paths": saved_paths
        }
        
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }


@app.get("/snapshot_dev/health")
async def snapshot_health():
    """ヘルスチェック"""
    return {"status": "ok", "service": "snapshot_dev"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8120)

