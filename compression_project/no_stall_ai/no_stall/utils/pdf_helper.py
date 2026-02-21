"""pdf_helper.py - 共通PDF生成ユーティリティ"""

try:
    from fpdf import FPDF
    FPDF_AVAILABLE = True
except ImportError:
    FPDF_AVAILABLE = False

from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional


def generate_arc_health_report(
    meta_analysis: Dict[str, Any],
    output_dir: str = "reports"
) -> str:
    """
    ARCヘルスレポートPDFを生成
    
    Parameters
    ----------
    meta_analysis : Dict[str, Any]
        MetaAuditMiniのmeta_analysisデータ
    output_dir : str
        出力ディレクトリ
    
    Returns
    -------
    str
        生成されたPDFファイルのパス
    """
    if not FPDF_AVAILABLE:
        raise ImportError("fpdf2パッケージが必要です: pip install fpdf2")
    
    arc_stats = meta_analysis.get("arc_stats", {})
    score = meta_analysis.get("arc_health_score", 0)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # 出力ディレクトリの準備
    base_path = Path(__file__).parent.parent.parent.parent  # no_stall_aiまで
    reports_dir = base_path / output_dir
    reports_dir.mkdir(parents=True, exist_ok=True)
    
    pdf_path = reports_dir / f"arc_health_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    
    pdf = FPDF()
    pdf.add_page()
    
    # タイトル
    pdf.set_font("Arial", "B", 16)
    pdf.cell(0, 10, "NoStall ARC Health Report", ln=True, align="C")
    
    pdf.ln(5)
    pdf.set_font("Arial", "", 10)
    pdf.cell(0, 8, f"Generated at: {now}", ln=True)
    
    pdf.ln(5)
    pdf.set_font("Arial", "B", 14)
    pdf.cell(0, 10, f"ARC Health Score: {score:.2f} / 100", ln=True)
    
    pdf.ln(5)
    pdf.set_font("Arial", "B", 12)
    pdf.cell(0, 10, "ARC Statistics:", ln=True)
    pdf.set_font("Arial", "", 11)
    
    # 基本統計
    if "total_cycles" in arc_stats:
        pdf.cell(0, 8, f"- Total Cycles: {arc_stats.get('total_cycles', 0)}", ln=True)
    if "success_rate" in arc_stats:
        pdf.cell(0, 8, f"- Success Rate: {arc_stats.get('success_rate', 0):.2f}%", ln=True)
    if "avg_retries" in arc_stats:
        pdf.cell(0, 8, f"- Avg Retries: {arc_stats.get('avg_retries', 0):.2f}", ln=True)
    if "avg_quality_score" in arc_stats:
        pdf.cell(0, 8, f"- Avg Quality Score: {arc_stats.get('avg_quality_score', 0):.2f}", ln=True)
    
    # エンジン別内訳
    engine_breakdown = arc_stats.get("engine_breakdown", {})
    if engine_breakdown:
        pdf.ln(3)
        pdf.set_font("Arial", "B", 11)
        pdf.cell(0, 8, "Engine Breakdown:", ln=True)
        pdf.set_font("Arial", "", 10)
        for engine, data in engine_breakdown.items():
            if isinstance(data, dict):
                count = data.get("count", 0)
                percentage = data.get("percentage", 0)
                pdf.cell(0, 7, f"  • {engine}: {count} cycles ({percentage:.2f}%)", ln=True)
            else:
                pdf.cell(0, 7, f"  • {engine}: {data}", ln=True)
    
    # 実行・検証統計
    exec_stats = arc_stats.get("execution_stats", {})
    verifier_stats = arc_stats.get("verification_stats", {})
    
    if exec_stats or verifier_stats:
        pdf.ln(5)
        pdf.set_font("Arial", "B", 11)
        pdf.cell(0, 8, "Component Statistics:", ln=True)
        pdf.set_font("Arial", "", 10)
        
        if exec_stats:
            pdf.cell(0, 7, f"  Execution: {exec_stats.get('total_executions', 0)} total, {exec_stats.get('success_rate', 0):.2f}% success", ln=True)
        if verifier_stats:
            pdf.cell(0, 7, f"  Verification: {verifier_stats.get('total_verifications', 0)} total, {verifier_stats.get('pass_rate', 0):.2f}% pass", ln=True)
            pdf.cell(0, 7, f"  Avg Quality: {verifier_stats.get('avg_quality_score', 0):.2f}", ln=True)
    
    # Safety統計
    safety_stats = meta_analysis.get("safety_stats", {})
    if safety_stats and safety_stats.get("total_audits", 0) > 0:
        pdf.ln(8)
        pdf.set_font("Arial", "B", 12)
        pdf.cell(0, 10, "Safety Performance:", ln=True)
        pdf.set_font("Arial", "", 11)
        
        safety_score = safety_stats.get("safety_score", 0)
        pdf.cell(0, 8, f"- Safety Score: {safety_score:.2f} / 100", ln=True)
        pdf.cell(0, 8, f"- Safe Code Ratio: {safety_stats.get('safe_ratio', 0):.2f}%", ln=True)
        pdf.cell(0, 8, f"- Total Audits: {safety_stats.get('total_audits', 0)}", ln=True)
        pdf.cell(0, 8, f"- Avg Risk Level: {safety_stats.get('avg_risk_level', 0):.2f}", ln=True)
        
        # 安全ステータス
        pdf.ln(3)
        if safety_score >= 90:
            safety_status = "✅ Excellent (Very Safe)"
        elif safety_score >= 70:
            safety_status = "⚙️ Good (Safe)"
        else:
            safety_status = "⚠️ Needs Improvement"
        pdf.cell(0, 8, f"Status: {safety_status}", ln=True)
    
    # Self-Healing統計
    self_healing_stats = meta_analysis.get("self_healing_stats", {})
    if self_healing_stats and self_healing_stats.get("total_repairs", 0) > 0:
        pdf.ln(8)
        pdf.set_font("Arial", "B", 12)
        pdf.cell(0, 10, "Self-Healing Performance:", ln=True)
        pdf.set_font("Arial", "", 11)
        
        healing_score = self_healing_stats.get("self_healing_score", 0)
        pdf.cell(0, 8, f"- Self-Healing Score: {healing_score:.2f} / 100", ln=True)
        pdf.cell(0, 8, f"- Success Rate: {self_healing_stats.get('success_rate', 0):.2f}%", ln=True)
        pdf.cell(0, 8, f"- Avg Repair Time: {self_healing_stats.get('avg_repair_time_sec', 0):.2f}s", ln=True)
        pdf.cell(0, 8, f"- Total Repairs: {self_healing_stats.get('total_repairs', 0)}", ln=True)
        
        # Mini別内訳
        mini_breakdown = self_healing_stats.get("mini_breakdown", {})
        if mini_breakdown:
            pdf.ln(3)
            pdf.set_font("Arial", "B", 10)
            pdf.cell(0, 7, "Repairs by Mini:", ln=True)
            pdf.set_font("Arial", "", 9)
            for mini, count in mini_breakdown.items():
                pdf.cell(0, 6, f"  • {mini}: {count}", ln=True)
        
        # 修復力ステータス
        pdf.ln(3)
        if healing_score >= 90:
            healing_status = "✅ Excellent (Fast Recovery)"
        elif healing_score >= 70:
            healing_status = "⚙️ Good (Reliable Recovery)"
        else:
            healing_status = "⚠️ Needs Improvement"
        pdf.cell(0, 8, f"Status: {healing_status}", ln=True)
    
    # Resilience Index
    resilience_index = meta_analysis.get("resilience_index", 0)
    if resilience_index > 0:
        pdf.ln(8)
        pdf.set_font("Arial", "B", 14)
        pdf.cell(0, 10, f"Resilience Index: {resilience_index:.2f} / 100", ln=True)
        pdf.set_font("Arial", "", 10)
        pdf.cell(0, 8, "(ARC Health 60% + Self-Healing 40%)", ln=True)
    
    # ステータスサマリー
    pdf.ln(8)
    pdf.set_font("Arial", "B", 12)
    pdf.cell(0, 10, "Status Summary:", ln=True)
    pdf.set_font("Arial", "", 11)
    
    if score >= 85:
        status_text = "✅ Stable & Self-Improving — The ARC loop shows high reliability and balanced retry efficiency."
    elif score >= 60:
        status_text = "⚙️ Normal — System performance is adequate but further tuning may improve stability."
    else:
        status_text = "⚠️ Unstable — Frequent retries or low-quality outputs detected. ReflectMini tuning recommended."
    
    pdf.multi_cell(0, 8, status_text)
    
    pdf.output(str(pdf_path))
    return str(pdf_path)


def generate_combined_report(
    meta_analysis: Dict[str, Any],
    qa_report: Optional[Dict[str, Any]] = None,
    stress_report: Optional[Dict[str, Any]] = None,
    output_dir: str = "reports"
) -> str:
    """
    統合レポートPDFを生成（ARC + QA + StressHarness）
    
    Parameters
    ----------
    meta_analysis : Dict[str, Any]
        MetaAuditMiniのmeta_analysisデータ
    qa_report : Optional[Dict[str, Any]]
        QAMiniのレポートデータ
    stress_report : Optional[Dict[str, Any]]
        StressHarnessMiniのレポートデータ
    output_dir : str
        出力ディレクトリ
    
    Returns
    -------
    str
        生成されたPDFファイルのパス
    """
    if not FPDF_AVAILABLE:
        raise ImportError("fpdf2パッケージが必要です: pip install fpdf2")
    
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # 出力ディレクトリの準備
    base_path = Path(__file__).parent.parent.parent.parent  # no_stall_aiまで
    reports_dir = base_path / output_dir
    reports_dir.mkdir(parents=True, exist_ok=True)
    
    pdf_path = reports_dir / f"nostall_full_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    
    pdf = FPDF()
    pdf.add_page()
    
    # タイトル
    pdf.set_font("Arial", "B", 18)
    pdf.cell(0, 12, "NoStall Full System Report", ln=True, align="C")
    
    pdf.ln(3)
    pdf.set_font("Arial", "", 10)
    pdf.cell(0, 8, f"Generated at: {now}", ln=True)
    
    # ARC Health Section
    pdf.ln(8)
    pdf.set_font("Arial", "B", 14)
    pdf.cell(0, 10, "1. ARC Health (Auto Reasoning Cycle)", ln=True)
    pdf.set_font("Arial", "", 11)
    
    arc_stats = meta_analysis.get("arc_stats", {})
    arc_score = meta_analysis.get("arc_health_score", 0)
    
    pdf.cell(0, 8, f"ARC Health Score: {arc_score:.2f} / 100", ln=True)
    if "success_rate" in arc_stats:
        pdf.cell(0, 8, f"Success Rate: {arc_stats.get('success_rate', 0):.2f}%", ln=True)
    if "avg_quality_score" in arc_stats:
        pdf.cell(0, 8, f"Avg Quality: {arc_stats.get('avg_quality_score', 0):.2f}", ln=True)
    
    # QA Section
    if qa_report:
        pdf.ln(5)
        pdf.set_font("Arial", "B", 14)
        pdf.cell(0, 10, "2. Quality Assurance", ln=True)
        pdf.set_font("Arial", "", 11)
        
        qa_score = qa_report.get("overall_quality_score", 0)
        pdf.cell(0, 8, f"Overall Quality Score: {qa_score:.2f} / 100", ln=True)
        if "uptime_percent" in qa_report:
            pdf.cell(0, 8, f"Uptime: {qa_report.get('uptime_percent', 0):.2f}%", ln=True)
        if "durability_score" in qa_report:
            pdf.cell(0, 8, f"Durability: {qa_report.get('durability_score', 0):.2f}", ln=True)
    
    # StressHarness Section
    if stress_report:
        pdf.ln(5)
        pdf.set_font("Arial", "B", 14)
        pdf.cell(0, 10, "3. Stress Harness (Durability)", ln=True)
        pdf.set_font("Arial", "", 11)
        
        if "durability_score" in stress_report:
            pdf.cell(0, 8, f"Durability Score: {stress_report.get('durability_score', 0):.2f}", ln=True)
        if "uptime_percent" in stress_report:
            pdf.cell(0, 8, f"Uptime: {stress_report.get('uptime_percent', 0):.2f}%", ln=True)
        if "repair_count" in stress_report:
            pdf.cell(0, 8, f"Repairs: {stress_report.get('repair_count', 0)}", ln=True)
    
    # Self-Healing統計（統合レポートにも含める）
    self_healing_stats = meta_analysis.get("self_healing_stats", {})
    if self_healing_stats and self_healing_stats.get("total_repairs", 0) > 0:
        pdf.ln(5)
        pdf.set_font("Arial", "B", 14)
        pdf.cell(0, 10, "4. Self-Healing Performance", ln=True)
        pdf.set_font("Arial", "", 11)
        
        healing_score = self_healing_stats.get("self_healing_score", 0)
        pdf.cell(0, 8, f"Self-Healing Score: {healing_score:.2f} / 100", ln=True)
        pdf.cell(0, 8, f"Success Rate: {self_healing_stats.get('success_rate', 0):.2f}%", ln=True)
        pdf.cell(0, 8, f"Avg Repair Time: {self_healing_stats.get('avg_repair_time_sec', 0):.2f}s", ln=True)
        pdf.cell(0, 8, f"Total Repairs: {self_healing_stats.get('total_repairs', 0)}", ln=True)
    
    # Overall Summary
    pdf.ln(8)
    pdf.set_font("Arial", "B", 14)
    pdf.cell(0, 10, "Overall System Status", ln=True)
    pdf.set_font("Arial", "", 11)
    
    # Resilience Indexを優先（なければ総合スコア）
    resilience_index = meta_analysis.get("resilience_index", 0)
    if resilience_index > 0:
        pdf.cell(0, 8, f"Resilience Index: {resilience_index:.2f} / 100", ln=True)
        pdf.cell(0, 8, "(ARC Health 60% + Self-Healing 40%)", ln=True)
        overall_score = resilience_index
    else:
        # 総合スコア計算（簡易版）
        scores = []
        if arc_score > 0:
            scores.append(arc_score)
        if qa_report and qa_report.get("overall_quality_score", 0) > 0:
            scores.append(qa_report.get("overall_quality_score", 0))
        if stress_report and stress_report.get("durability_score", 0) > 0:
            scores.append(stress_report.get("durability_score", 0))
        
        overall_score = sum(scores) / len(scores) if scores else 0
        pdf.cell(0, 8, f"Overall System Score: {overall_score:.2f} / 100", ln=True)
    
    if overall_score >= 85:
        pdf.multi_cell(0, 8, "✅ System is operating at optimal levels with high reliability and self-improvement capabilities.")
    elif overall_score >= 60:
        pdf.multi_cell(0, 8, "⚙️ System is functioning normally with room for optimization.")
    else:
        pdf.multi_cell(0, 8, "⚠️ System requires attention and tuning for improved stability.")
    
    pdf.output(str(pdf_path))
    return str(pdf_path)

