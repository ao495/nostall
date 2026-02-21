"""report_builder.py - PDF/HTMLレポート生成"""

from datetime import datetime
from pathlib import Path
from typing import Dict, Any

try:
    from fpdf import FPDF
    FPDF_AVAILABLE = True
except ImportError:
    FPDF_AVAILABLE = False


def build_pdf(summary: Dict[str, Any], out_path: str = None) -> str:
    """PDFレポートを生成"""
    if not FPDF_AVAILABLE:
        raise ImportError("fpdf2パッケージが必要です: pip install fpdf2")
    
    if out_path is None:
        out_dir = Path(__file__).parent.parent.parent.parent.parent / "reports"
        out_dir.mkdir(exist_ok=True)
        out_path = str(out_dir / f"stress_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf")
    
    pdf = FPDF()
    pdf.add_page()
    
    # タイトル
    pdf.set_font("Arial", "B", 16)
    pdf.cell(200, 10, "NoStall Stress Harness Report", ln=True, align="C")
    
    pdf.ln(10)
    pdf.set_font("Arial", size=12)
    
    # サマリー情報
    if summary.get("status") == "no_data":
        pdf.cell(0, 10, "データがありません", ln=True)
        pdf.output(out_path)
        return out_path
    
    # 主要指標
    pdf.set_font("Arial", "B", 14)
    pdf.cell(0, 10, "耐久性指標", ln=True)
    pdf.set_font("Arial", size=12)
    pdf.ln(5)
    
    metrics = [
        ("耐久スコア", f"{summary.get('durability_score', 0):.2f} / 100"),
        ("アップタイム", f"{summary.get('uptime_percent', 0):.2f}%"),
        ("平均レイテンシー", f"{summary.get('avg_latency_ms', 0):.2f} ms"),
        ("最大レイテンシー", f"{summary.get('max_latency_ms', 0):.2f} ms"),
        ("平均CPU使用率", f"{summary.get('avg_cpu_percent', 0):.2f}%"),
        ("最大CPU使用率", f"{summary.get('max_cpu_percent', 0):.2f}%"),
    ]
    
    for label, value in metrics:
        pdf.cell(0, 8, f"{label}: {value}", ln=True)
    
    pdf.ln(5)
    
    # 修復統計
    pdf.set_font("Arial", "B", 14)
    pdf.cell(0, 10, "修復統計", ln=True)
    pdf.set_font("Arial", size=12)
    pdf.ln(5)
    
    repair_metrics = [
        ("修復回数", summary.get("repair_count", 0)),
        ("再起動回数", summary.get("restart_count", 0)),
        ("サンプル数", summary.get("sample_size", 0)),
    ]
    
    for label, value in repair_metrics:
        pdf.cell(0, 8, f"{label}: {value}", ln=True)
    
    pdf.ln(5)
    
    # 時間情報
    pdf.set_font("Arial", size=10)
    pdf.cell(0, 8, f"最初の記録: {summary.get('first_record', 'N/A')}", ln=True)
    pdf.cell(0, 8, f"最後の記録: {summary.get('last_record', 'N/A')}", ln=True)
    pdf.ln(5)
    pdf.cell(0, 8, f"レポート生成時刻: {datetime.now().isoformat()}", ln=True)
    
    pdf.output(out_path)
    return out_path


def build_html(summary: Dict[str, Any], out_path: str = None) -> str:
    """HTMLレポートを生成"""
    if out_path is None:
        out_dir = Path(__file__).parent.parent.parent.parent.parent / "reports"
        out_dir.mkdir(exist_ok=True)
        out_path = str(out_dir / f"stress_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
    
    if summary.get("status") == "no_data":
        html_content = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>NoStall Stress Harness Report</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 40px; }
        h1 { color: #333; }
        .no-data { color: #999; }
    </style>
</head>
<body>
    <h1>NoStall Stress Harness Report</h1>
    <p class="no-data">データがありません</p>
</body>
</html>
"""
    else:
        durability_score = summary.get("durability_score", 0)
        score_color = "#0f0" if durability_score >= 90 else "#ff0" if durability_score >= 70 else "#f00"
        
        html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>NoStall Stress Harness Report</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }}
        .container {{ background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        h1 {{ color: #333; border-bottom: 3px solid #007bff; padding-bottom: 10px; }}
        h2 {{ color: #555; margin-top: 30px; }}
        .metrics {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 15px; margin: 20px 0; }}
        .metric {{ background: #f8f9fa; padding: 15px; border-radius: 5px; border-left: 4px solid #007bff; }}
        .metric-label {{ font-weight: bold; color: #666; font-size: 0.9em; }}
        .metric-value {{ font-size: 1.5em; color: #333; margin-top: 5px; }}
        .durability-score {{ font-size: 2em; font-weight: bold; color: {score_color}; }}
        .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid #ddd; color: #999; font-size: 0.9em; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>NoStall Stress Harness Report</h1>
        
        <h2>耐久性指標</h2>
        <div class="metrics">
            <div class="metric">
                <div class="metric-label">耐久スコア</div>
                <div class="metric-value durability-score">{durability_score:.2f} / 100</div>
            </div>
            <div class="metric">
                <div class="metric-label">アップタイム</div>
                <div class="metric-value">{summary.get('uptime_percent', 0):.2f}%</div>
            </div>
            <div class="metric">
                <div class="metric-label">平均レイテンシー</div>
                <div class="metric-value">{summary.get('avg_latency_ms', 0):.2f} ms</div>
            </div>
            <div class="metric">
                <div class="metric-label">最大レイテンシー</div>
                <div class="metric-value">{summary.get('max_latency_ms', 0):.2f} ms</div>
            </div>
            <div class="metric">
                <div class="metric-label">平均CPU使用率</div>
                <div class="metric-value">{summary.get('avg_cpu_percent', 0):.2f}%</div>
            </div>
            <div class="metric">
                <div class="metric-label">最大CPU使用率</div>
                <div class="metric-value">{summary.get('max_cpu_percent', 0):.2f}%</div>
            </div>
        </div>
        
        <h2>修復統計</h2>
        <div class="metrics">
            <div class="metric">
                <div class="metric-label">修復回数</div>
                <div class="metric-value">{summary.get('repair_count', 0)}</div>
            </div>
            <div class="metric">
                <div class="metric-label">再起動回数</div>
                <div class="metric-value">{summary.get('restart_count', 0)}</div>
            </div>
            <div class="metric">
                <div class="metric-label">サンプル数</div>
                <div class="metric-value">{summary.get('sample_size', 0)}</div>
            </div>
        </div>
        
        <div class="footer">
            <p>最初の記録: {summary.get('first_record', 'N/A')}</p>
            <p>最後の記録: {summary.get('last_record', 'N/A')}</p>
            <p>レポート生成時刻: {datetime.now().isoformat()}</p>
        </div>
    </div>
</body>
</html>
"""
    
    Path(out_path).write_text(html_content, encoding="utf-8")
    return out_path

