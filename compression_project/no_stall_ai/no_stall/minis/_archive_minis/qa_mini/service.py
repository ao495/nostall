"""service.py - FastAPI + エンドポイント"""

from fastapi import FastAPI
import requests
from .qa_core import build_report, get_latest_report

app = FastAPI(title="QAMini", version="0.1")

META_AUDIT_URL = "http://127.0.0.1:8408"
STRESS_HARNESS_URL = "http://127.0.0.1:8403"


@app.get("/qa/report")
def get_qa_report():
    """StressHarness + PatchMini 統合品質レポート"""
    report = build_report()
    return {"status": "ok", "qa_report": report}


@app.get("/qa/latest")
def get_latest_qa_report():
    """保存済みの最新レポートを取得"""
    report = get_latest_report()
    return {"status": "ok", "qa_report": report}


@app.get("/qa/report/full")
def get_full_report():
    """ARC + QA + StressHarness 統合フルレポート"""
    try:
        # QAMiniレポート
        qa_report = build_report()
        
        # MetaAuditMiniからARC統計を取得
        meta_analysis = {}
        try:
            meta_resp = requests.get(f"{META_AUDIT_URL}/audit/status", timeout=10)
            if meta_resp.status_code == 200:
                meta_data = meta_resp.json()
                meta_analysis = meta_data.get("audit", {}).get("meta_analysis", {})
        except Exception:
            pass
        
        # StressHarnessMiniから統計を取得
        stress_report = {}
        try:
            stress_resp = requests.get(f"{STRESS_HARNESS_URL}/summary", timeout=5)
            if stress_resp.status_code == 200:
                stress_data = stress_resp.json()
                stress_report = stress_data if stress_data.get("status") == "ok" else {}
        except Exception:
            pass
        
        return {
            "status": "ok",
            "full_report": {
                "qa": qa_report,
                "arc": meta_analysis,
                "stress": stress_report
            }
        }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }


@app.get("/qa/report/pdf")
def generate_full_pdf_report():
    """ARC + QA + StressHarness 統合PDFレポート生成"""
    try:
        # 各レポートを取得
        qa_report = build_report()
        
        # MetaAuditMiniからARC統計を取得
        meta_analysis = {}
        try:
            meta_resp = requests.get(f"{META_AUDIT_URL}/audit/status", timeout=10)
            if meta_resp.status_code == 200:
                meta_data = meta_resp.json()
                meta_analysis = meta_data.get("audit", {}).get("meta_analysis", {})
        except Exception:
            pass
        
        # StressHarnessMiniから統計を取得
        stress_report = {}
        try:
            stress_resp = requests.get(f"{STRESS_HARNESS_URL}/summary", timeout=5)
            if stress_resp.status_code == 200:
                stress_data = stress_resp.json()
                stress_report = stress_data if stress_data.get("status") == "ok" else {}
        except Exception:
            pass
        
        # PDF生成
        from no_stall_ai.no_stall.utils.pdf_helper import generate_combined_report
        
        pdf_path = generate_combined_report(
            meta_analysis=meta_analysis,
            qa_report=qa_report if qa_report.get("status") == "ok" else None,
            stress_report=stress_report
        )
        
        return {
            "status": "ok",
            "pdf_path": pdf_path,
            "reports": {
                "qa": qa_report,
                "arc": meta_analysis,
                "stress": stress_report
            }
        }
    except ImportError as e:
        return {
            "status": "error",
            "message": str(e),
            "hint": "fpdf2パッケージが必要です: pip install fpdf2"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }

