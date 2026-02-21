"""service.py - FastAPIインターフェース"""

from fastapi import FastAPI, Query, Request, Body
from pydantic import BaseModel
from typing import Optional, Dict, Any
from .guard_core import scan_input, get_threat_statistics
from .audit_core import audit_code_safety, get_audit_statistics

app = FastAPI(title="GuardMini", version="0.2")


class ScanRequest(BaseModel):
    """スキャンリクエストモデル"""
    input: str
    source: Optional[str] = "unknown"
    check_resources: Optional[bool] = True


@app.get("/scan")
def scan(
    input: str = Query(..., description="スキャンする入力文字列"),
    source: str = Query("unknown", description="入力元（Mini名など）"),
    check_resources: bool = Query(True, description="リソース監視を有効にするか")
):
    """入力文字列をスキャンし、危険パターンを検出"""
    result = scan_input(input, source, check_resources)
    return {"status": "ok", "result": result}


@app.post("/scan")
def scan_post(request: ScanRequest):
    """入力文字列をスキャン（POST版）"""
    result = scan_input(
        request.input,
        request.source or "unknown",
        request.check_resources if request.check_resources is not None else True
    )
    return {"status": "ok", "result": result}


@app.get("/statistics")
def statistics():
    """脅威検知の統計を取得"""
    stats = get_threat_statistics()
    return {"status": "ok", "statistics": stats}


@app.post("/audit_code")
def audit_code(
    code: str = Body(..., description="監査するコード"),
    code_id: Optional[str] = Body(None, description="コードID（ログ用）")
) -> Dict[str, Any]:
    """
    コードの安全性を監査（静的解析＋危険検知）
    """
    result = audit_code_safety(code, code_id=code_id)
    return {
        "status": "ok",
        "audit": result
    }


@app.get("/audit/statistics")
def audit_statistics() -> Dict[str, Any]:
    """コード監査の統計を取得"""
    stats = get_audit_statistics()
    return {
        "status": "ok",
        "audit_statistics": stats
    }

