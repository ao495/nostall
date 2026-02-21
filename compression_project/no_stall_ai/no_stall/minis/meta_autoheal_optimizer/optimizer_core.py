"""
optimizer_core.py
MetaAutoHealOptimizer のコアロジック：レポート解析・トレンド分析・ポリシー更新生成
"""
import json
import logging
import statistics
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from collections import Counter

logger = logging.getLogger("meta_autoheal_optimizer")

# パス設定
BASE_DIR = Path(__file__).resolve().parents[4]  # compression_projectまで
REPORT_DIR = BASE_DIR / "no_stall_ai" / "no_stall" / "reports" / "auto_heal"
POLICY_PATH = BASE_DIR / "no_stall_ai" / "no_stall" / "minis" / "meta_autoheal_optimizer" / "auto_heal_policy.json"


def load_latest_report() -> Optional[Dict[str, Any]]:
    """
    最新の週次レポートを読み込む
    
    Returns:
        最新のレポートデータ、見つからない場合はNone
    """
    if not REPORT_DIR.exists():
        logger.warning(f"[MetaAutoHealOptimizer] Report directory not found: {REPORT_DIR}")
        return None
    
    try:
        # 週次レポートを優先的に探す
        weekly_reports = sorted(
            REPORT_DIR.glob("auto_heal_weekly_*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True
        )
        
        if weekly_reports:
            with open(weekly_reports[0], "r", encoding="utf-8") as f:
                report = json.load(f)
            logger.info(f"[MetaAutoHealOptimizer] Loaded latest weekly report: {weekly_reports[0].name}")
            return report
        
        # 週次レポートがない場合は最新のレポートを探す
        all_reports = sorted(
            REPORT_DIR.glob("*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True
        )
        
        if all_reports:
            with open(all_reports[0], "r", encoding="utf-8") as f:
                report = json.load(f)
            logger.info(f"[MetaAutoHealOptimizer] Loaded latest report: {all_reports[0].name}")
            return report
        
        return None
        
    except Exception as e:
        logger.error(f"[MetaAutoHealOptimizer] Failed to load latest report: {e}")
        return None


def load_multiple_reports(days: int = 14) -> List[Dict[str, Any]]:
    """
    過去N日分のレポートを読み込む
    
    Args:
        days: 過去何日分を読み込むか
    
    Returns:
        レポートデータのリスト
    """
    if not REPORT_DIR.exists():
        return []
    
    cutoff = datetime.now() - timedelta(days=days)
    reports = []
    
    try:
        for report_file in REPORT_DIR.glob("*.json"):
            try:
                mtime = datetime.fromtimestamp(report_file.stat().st_mtime)
                if mtime >= cutoff:
                    with open(report_file, "r", encoding="utf-8") as f:
                        reports.append(json.load(f))
            except Exception:
                continue
        
        # 日付順にソート
        reports.sort(key=lambda r: r.get("period", ""), reverse=True)
        return reports
        
    except Exception as e:
        logger.error(f"[MetaAutoHealOptimizer] Failed to load multiple reports: {e}")
        return []


def analyze_trends(report: Dict[str, Any], historical_reports: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """
    レポートからトレンドを分析
    
    Args:
        report: 現在のレポート
        historical_reports: 過去のレポート（オプション）
    
    Returns:
        トレンド分析結果
    """
    # 頻出エラーを抽出
    top_errors = report.get("top_errors", [])
    dominant_errors = [err[0] for err in top_errors[:3]] if top_errors else []
    
    # 成功率のトレンド分析
    current_success_rate = report.get("success_rate", 0.0)
    
    trend_score = 0.0
    trend_direction = "stable"
    
    if historical_reports and len(historical_reports) > 1:
        # 過去の成功率と比較
        historical_rates = [r.get("success_rate", 0.0) for r in historical_reports[-3:]]
        if historical_rates:
            avg_historical = statistics.mean(historical_rates)
            trend_score = current_success_rate - avg_historical
            
            if trend_score > 5:
                trend_direction = "improving"
            elif trend_score < -5:
                trend_direction = "declining"
    else:
        # 単一レポートの場合、目標値（80%）との比較
        trend_score = current_success_rate - 80.0
        if trend_score > 0:
            trend_direction = "good"
        else:
            trend_direction = "needs_improvement"
    
    # 推奨事項を生成
    recommendations = []
    
    if current_success_rate < 70:
        recommendations.append("修復成功率が低いため、Auto-Healの適用範囲を拡大することを検討")
    
    if dominant_errors:
        for err in dominant_errors[:2]:  # 上位2つ
            recommendations.append(f"エラー '{err}' が頻発しているため、優先度を上げて早期対応")
    
    if report.get("avg_time", 0) > 5.0:
        recommendations.append("平均修復時間が長いため、修復プロセスの最適化を検討")
    
    if not recommendations:
        recommendations.append("現在のポリシーは良好です。継続監視を推奨")
    
    return {
        "dominant_errors": dominant_errors,
        "trend_score": round(trend_score, 2),
        "trend_direction": trend_direction,
        "current_success_rate": current_success_rate,
        "recommendations": recommendations,
        "total_errors": report.get("total_errors", 0),
        "auto_heal_attempts": report.get("auto_heal_attempts", 0)
    }


def generate_policy_update(trends: Dict[str, Any], current_policy: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    トレンド分析結果からポリシー更新案を生成
    
    Args:
        trends: トレンド分析結果
        current_policy: 現在のポリシー（オプション）
    
    Returns:
        更新されたポリシー
    """
    # 現在のポリシーを読み込む
    if current_policy is None:
        current_policy = load_current_policy()
    
    # Auto-Heal閾値の調整
    current_threshold = current_policy.get("auto_heal_threshold", 0.7)
    
    # 成功率に基づいて閾値を調整
    success_rate = trends.get("current_success_rate", 80.0)
    trend_direction = trends.get("trend_direction", "stable")
    
    if trend_direction == "improving" and success_rate > 85:
        # 改善傾向で成功率が高い → 閾値を少し上げてより積極的に
        new_threshold = min(0.9, current_threshold + 0.1)
    elif trend_direction == "declining" or success_rate < 70:
        # 悪化傾向または成功率が低い → 閾値を下げて慎重に
        new_threshold = max(0.5, current_threshold - 0.1)
    else:
        # 現状維持
        new_threshold = current_threshold
    
    # 優先エラーリスト
    priority_errors = trends.get("dominant_errors", [])
    
    # リトライ回数の調整
    retry_count = current_policy.get("retry_count", 1)
    if trends.get("auto_heal_attempts", 0) > 0:
        success_rate = trends.get("current_success_rate", 0)
        if success_rate < 70:
            retry_count = min(3, retry_count + 1)
        elif success_rate > 90:
            retry_count = max(1, retry_count - 1)
    
    policy = {
        "auto_heal_threshold": round(new_threshold, 2),
        "priority_errors": priority_errors,
        "retry_count": retry_count,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "trend_analysis": {
            "trend_score": trends.get("trend_score", 0),
            "trend_direction": trend_direction,
            "success_rate": success_rate
        },
        "recommendations": trends.get("recommendations", [])
    }
    
    return policy


def load_current_policy() -> Dict[str, Any]:
    """
    現在のポリシーを読み込む
    
    Returns:
        現在のポリシー（デフォルト値含む）
    """
    if POLICY_PATH.exists():
        try:
            with open(POLICY_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"[MetaAutoHealOptimizer] Failed to load current policy: {e}")
    
    # デフォルトポリシー
    return {
        "auto_heal_threshold": 0.7,
        "priority_errors": [],
        "retry_count": 1,
        "updated_at": datetime.now().isoformat(timespec="seconds")
    }


def save_policy(policy: Dict[str, Any]) -> bool:
    """
    ポリシーを保存
    
    Args:
        policy: 保存するポリシー
    
    Returns:
        保存成功時True
    """
    try:
        POLICY_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(POLICY_PATH, "w", encoding="utf-8") as f:
            json.dump(policy, f, ensure_ascii=False, indent=2)
        logger.info(f"[MetaAutoHealOptimizer] Policy saved: {POLICY_PATH}")
        return True
    except Exception as e:
        logger.error(f"[MetaAutoHealOptimizer] Failed to save policy: {e}")
        return False


def optimize_policy() -> Dict[str, Any]:
    """
    ポリシー最適化を実行
    
    Returns:
        最適化結果
    """
    # 最新レポートを読み込む
    latest_report = load_latest_report()
    if not latest_report:
        return {
            "status": "no_reports",
            "message": "レポートが見つかりません"
        }
    
    # 過去レポートも読み込む（トレンド分析用）
    historical_reports = load_multiple_reports(days=14)
    
    # トレンド分析
    trends = analyze_trends(latest_report, historical_reports)
    
    # ポリシー更新案を生成
    current_policy = load_current_policy()
    new_policy = generate_policy_update(trends, current_policy)
    
    # ポリシーを保存
    save_success = save_policy(new_policy)
    
    return {
        "status": "optimized" if save_success else "failed",
        "policy": new_policy,
        "trends": trends,
        "previous_policy": current_policy,
        "timestamp": datetime.now().isoformat(timespec="seconds")
    }

