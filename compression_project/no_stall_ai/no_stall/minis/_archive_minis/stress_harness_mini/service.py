"""service.py - FastAPIインターフェース"""

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from pathlib import Path
from .harness_core import summarize_logs
from .report_builder import build_pdf, build_html

app = FastAPI(title="StressHarnessMini", version="0.1")


@app.get("/summary")
def get_summary():
    """耐久性指標のサマリーを取得"""
    return summarize_logs()


@app.get("/report")
def generate_report(format: str = Query("pdf", regex="^(pdf|html)$")):
    """レポートを生成（PDFまたはHTML）"""
    summary = summarize_logs()
    
    if summary.get("status") == "no_data":
        return {"status": "error", "message": "データがありません"}
    
    try:
        if format == "pdf":
            path = build_pdf(summary)
        else:
            path = build_html(summary)
        
        return {
            "status": "ok",
            "path": path,
            "format": format,
            "summary": summary
        }
    except ImportError as e:
        return {
            "status": "error",
            "message": str(e),
            "hint": "PDF生成には fpdf2 パッケージが必要です: pip install fpdf2"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }


@app.get("/report/download")
def download_report(format: str = Query("pdf", regex="^(pdf|html)$")):
    """レポートファイルをダウンロード"""
    summary = summarize_logs()
    
    if summary.get("status") == "no_data":
        return {"status": "error", "message": "データがありません"}
    
    try:
        if format == "pdf":
            path = build_pdf(summary)
            media_type = "application/pdf"
        else:
            path = build_html(summary)
            media_type = "text/html"
        
        return FileResponse(
            path,
            media_type=media_type,
            filename=Path(path).name
        )
    except ImportError as e:
        return {
            "status": "error",
            "message": str(e),
            "hint": "PDF生成には fpdf2 パッケージが必要です: pip install fpdf2"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }

