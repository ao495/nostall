# no_stall_ai/no_stall/dashboard/__init__.py
"""Dashboard package for NoStall cluster monitoring"""

from .data_loader import DashboardMetrics, build_dashboard_metrics
from .html_reporter import generate_html_report, render_html
from .cli_dashboard import run_cli_dashboard
from .api_routes import router as dashboard_router

__all__ = [
    "DashboardMetrics",
    "build_dashboard_metrics",
    "generate_html_report",
    "render_html",
    "run_cli_dashboard",
    "dashboard_router",
]














