"""
service.py
SelfDiagnosticMini の FastAPI サービス
"""

from fastapi import FastAPI
from pydantic import BaseModel
from .self_diagnostic_core import SelfDiagnosticCore
import logging

logger = logging.getLogger("SelfDiagnosticMini")
logger.setLevel(logging.INFO)

app = FastAPI(title="SelfDiagnosticMini")

core = SelfDiagnosticCore(logger)


class DiagnoseResult(BaseModel):
    hub: dict
    commander: dict
    minis: dict
    tests: dict


@app.get("/diagnose")
async def diagnose():
    """全診断を実行"""
    result = core.diagnose_all()
    return result


@app.post("/fix")
async def fix():
    """診断＋自動修復を実行"""
    diag = core.diagnose_all()
    fixes = core.auto_fix(diag)
    return {"diagnose": diag, "fixes": fixes}


@app.get("/status")
async def status():
    """ステータス確認"""
    return {"status": "SelfDiagnosticMini running"}


@app.get("/health")
async def health():
    """ヘルスチェック"""
    return {"status": "ok", "service": "SelfDiagnosticMini"}

