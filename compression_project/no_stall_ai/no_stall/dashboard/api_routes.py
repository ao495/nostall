# no_stall_ai/no_stall/dashboard/api_routes.py
"""
API エンドポイント - FastAPI で /dashboard/json と /dashboard/html を提供
"""
from __future__ import annotations

from fastapi import APIRouter, Response
from .data_loader import build_dashboard_metrics
from .html_reporter import render_html

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/json")
def get_dashboard_json():
    """JSON形式でダッシュボードデータを返す"""
    metrics = build_dashboard_metrics()
    return metrics.as_dict()


@router.get("/html")
def get_dashboard_html():
    """HTML形式でダッシュボードを返す"""
    metrics = build_dashboard_metrics()
    html = render_html(metrics)
    return Response(content=html, media_type="text/html; charset=utf-8")


@router.get("/")
def dashboard_root():
    """ダッシュボードルート"""
    return {
        "status": "ok",
        "message": "NoStall Dashboard API",
        "endpoints": {
            "json": "/dashboard/json",
            "html": "/dashboard/html",
            "factory_summary": "/api/factory/summary-viewer"
        }
    }












