"""
reporter.py
レポート生成モジュール（Markdown & JSON）
"""
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, Any

from .health_score import get_status_emoji

# レポートディレクトリ
REPORTS_DIR = Path(__file__).resolve().parents[1] / "reports"


def save_report(results: Dict[str, Any], score: int) -> None:
    """
    テスト結果をMarkdownとJSONで保存
    
    Parameters
    ----------
    results : dict
        APIテスト結果
    score : int
        健康スコア
    """
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    emoji = get_status_emoji(score)
    
    # Markdownレポート生成
    report_md = f"""# NoStall Ecosystem Health Report

**Generated:** {timestamp}

## Health Score: {emoji} **{score}/100**

---

## Test Results

"""
    
    for name, result in results.items():
        status = result.get("status", "N/A")
        elapsed = result.get("elapsed", 0)
        raw = result.get("raw", "")
        
        # ステータスに応じたマーク
        if status and 200 <= status < 300:
            status_mark = "[OK]"
        elif status and 500 <= status < 600:
            status_mark = "[WARN]"
        else:
            status_mark = "[FAIL]"
        
        report_md += f"### {status_mark} {name}\n\n"
        report_md += f"- **Status Code:** `{status}`\n"
        report_md += f"- **Response Time:** `{elapsed:.2f}s`\n"
        
        # パース済みレスポンスがある場合は表示
        parsed = result.get("parsed")
        if parsed:
            report_md += f"- **Response:**\n```json\n{json.dumps(parsed, ensure_ascii=False, indent=2)}\n```\n"
        elif raw:
            report_md += f"- **Raw Response:** `{raw[:100]}...`\n"
        
        report_md += "\n"
    
    # サマリー
    report_md += "---\n\n"
    report_md += "## Summary\n\n"
    
    passed = sum(1 for r in results.values() if r.get("status") and 200 <= r.get("status") < 300)
    failed = len(results) - passed
    
    report_md += f"- **Total Tests:** {len(results)}\n"
    report_md += f"- **Passed:** {passed}\n"
    report_md += f"- **Failed:** {failed}\n"
    report_md += f"- **Health Score:** {score}/100\n"
    
    # ファイルに保存
    md_path = REPORTS_DIR / "health_report.md"
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(report_md)
    
    print(f"  [OK] Markdown report saved: {md_path}")
    
    # JSONレポート生成
    json_data = {
        "timestamp": timestamp,
        "score": score,
        "summary": {
            "total": len(results),
            "passed": passed,
            "failed": failed
        },
        "results": results
    }
    
    json_path = REPORTS_DIR / "health_report.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(json_data, f, ensure_ascii=False, indent=2)
    
    print(f"  [OK] JSON report saved: {json_path}")

