"""
audit_core.py
Self-AuditMini のコアロジック：ReasoningLog解析と自己評価スコア算出
"""
import json
import logging
import statistics
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from collections import defaultdict

logger = logging.getLogger("self_audit_mini")

# ログパス定義
BASE_PATH = Path(__file__).resolve().parents[4]  # compression_projectまで
REASONING_LOG_DIR = (
    BASE_PATH / "no_stall_ai" / "no_stall" / "minis" / "reasoning_log_mini" / "reasoning_logs"
)


def load_reasoning_logs(days: int = 7) -> List[Dict[str, Any]]:
    """
    過去N日分のReasoningLogを読み込む
    
    Args:
        days: 過去何日分を読み込むか
    
    Returns:
        ログレコードのリスト
    """
    records = []
    
    try:
        for i in range(days):
            target_date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
            log_file = REASONING_LOG_DIR / f"{target_date}.jsonl"
            if log_file.exists():
                with open(log_file, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.strip():
                            try:
                                records.append(json.loads(line))
                            except json.JSONDecodeError:
                                continue
        
        # タイムスタンプでソート（古い順）
        records.sort(key=lambda x: x.get("timestamp", ""))
        return records
        
    except Exception as e:
        logger.error(f"[SelfAudit] Failed to load reasoning logs: {e}")
        return []


def calculate_consistency_score(logs: List[Dict[str, Any]]) -> float:
    """
    一貫性スコアを計算
    
    同条件（同じmini、同じtask）での判断の一貫性を評価
    
    Args:
        logs: ReasoningLogのリスト
    
    Returns:
        一貫性スコア（0.0-1.0）
    """
    if not logs:
        return 0.0
    
    # Mini + Task でグループ化
    groups = defaultdict(list)
    for log in logs:
        mini = log.get("mini", "Unknown")
        task = log.get("task", "Unknown")
        key = f"{mini}:{task}"
        groups[key].append(log)
    
    consistency_scores = []
    
    for key, group_logs in groups.items():
        if len(group_logs) < 2:
            continue  # 比較対象が少ない場合はスキップ
        
        # 同じ条件での判断結果を比較
        decisions = [log.get("decision") for log in group_logs if log.get("decision")]
        outcomes = [log.get("outcome") for log in group_logs if log.get("outcome")]
        
        # Decisionの一貫性
        if decisions:
            unique_decisions = len(set(str(d) for d in decisions))
            total_decisions = len(decisions)
            decision_consistency = 1.0 - (unique_decisions / total_decisions) if total_decisions > 0 else 0.0
            consistency_scores.append(decision_consistency)
        
        # Outcomeの一貫性（成功/失敗の傾向）
        if outcomes:
            # 成功/失敗の判定
            success_count = sum(1 for o in outcomes if _is_success_outcome(o))
            total_count = len(outcomes)
            if total_count > 0:
                success_rate = success_count / total_count
                # 成功率が0.5に近いほど一貫性が低い（0.0 or 1.0に近いほど一貫性が高い）
                outcome_consistency = 1.0 - abs(success_rate - 0.5) * 2
                consistency_scores.append(outcome_consistency)
    
    return statistics.mean(consistency_scores) if consistency_scores else 0.0


def calculate_drift_rate(logs: List[Dict[str, Any]], window_size: int = 10) -> float:
    """
    ドリフト率を計算
    
    時系列での判断の変化率を評価
    
    Args:
        logs: ReasoningLogのリスト（時系列順）
        window_size: 比較ウィンドウサイズ
    
    Returns:
        ドリフト率（0.0-1.0、高いほど変化が大きい）
    """
    if len(logs) < window_size * 2:
        return 0.0
    
    # 時系列でウィンドウを比較
    drift_scores = []
    
    for i in range(0, len(logs) - window_size * 2, window_size):
        window1 = logs[i:i + window_size]
        window2 = logs[i + window_size:i + window_size * 2]
        
        # 各ウィンドウの特徴を抽出
        w1_decisions = [log.get("decision") for log in window1 if log.get("decision")]
        w2_decisions = [log.get("decision") for log in window2 if log.get("decision")]
        
        if w1_decisions and w2_decisions:
            # 決定の分布を比較
            w1_dist = _calculate_decision_distribution(w1_decisions)
            w2_dist = _calculate_decision_distribution(w2_decisions)
            
            # 分布の差を計算（Jensen-Shannon divergenceの簡易版）
            drift = _calculate_distribution_drift(w1_dist, w2_dist)
            drift_scores.append(drift)
    
    return statistics.mean(drift_scores) if drift_scores else 0.0


def calculate_insight_density(logs: List[Dict[str, Any]]) -> float:
    """
    インサイト密度を計算
    
    思考の深さ（context情報の豊富さ、判断の詳細度）を評価
    
    Args:
        logs: ReasoningLogのリスト
    
    Returns:
        インサイト密度（0.0-1.0）
    """
    if not logs:
        return 0.0
    
    insight_scores = []
    
    for log in logs:
        score = 0.0
        
        # Context情報の豊富さ
        context = log.get("context", {})
        if context:
            context_keys = len(context)
            score += min(context_keys / 10.0, 1.0) * 0.3  # 最大30%のスコア
        
        # Decisionの詳細度
        decision = log.get("decision")
        if decision:
            if isinstance(decision, dict):
                score += 0.3  # 構造化されている
            elif isinstance(decision, str) and len(decision) > 20:
                score += 0.2  # 詳細な説明がある
        
        # Result情報の詳細度
        result = log.get("result", {})
        if result:
            if isinstance(result, dict) and len(result) > 2:
                score += 0.2  # 複数の結果項目がある
        
        # Input情報の詳細度
        input_data = log.get("input", {})
        if input_data:
            if isinstance(input_data, dict) and len(input_data) > 1:
                score += 0.2  # 複数の入力項目がある
        
        insight_scores.append(score)
    
    return statistics.mean(insight_scores) if insight_scores else 0.0


def calculate_improvement_trend(logs: List[Dict[str, Any]], window_size: int = 20) -> float:
    """
    改善トレンドを計算
    
    時系列での成功率の向上傾向を評価
    
    Args:
        logs: ReasoningLogのリスト（時系列順）
        window_size: 比較ウィンドウサイズ
    
    Returns:
        改善トレンド（-1.0-1.0、正の値は改善、負の値は悪化）
    """
    if len(logs) < window_size * 2:
        return 0.0
    
    # 前半と後半の成功率を比較
    first_half = logs[:len(logs)//2]
    second_half = logs[len(logs)//2:]
    
    first_success_rate = _calculate_success_rate(first_half)
    second_success_rate = _calculate_success_rate(second_half)
    
    # 改善率（-1.0から1.0の範囲に正規化）
    improvement = second_success_rate - first_success_rate
    return max(-1.0, min(1.0, improvement))


def compute_self_audit(days: int = 7) -> Dict[str, Any]:
    """
    Self-Auditを実行してスコアを算出
    
    Args:
        days: 過去何日分を解析するか
    
    Returns:
        Self-Audit結果の辞書
    """
    logs = load_reasoning_logs(days=days)
    
    if not logs:
        return {
            "status": "no_data",
            "message": "No reasoning logs found",
            "scores": {}
        }
    
    # 各種スコアを計算
    consistency_score = calculate_consistency_score(logs)
    drift_rate = calculate_drift_rate(logs)
    insight_density = calculate_insight_density(logs)
    improvement_trend = calculate_improvement_trend(logs)
    
    # 総合スコア（重み付き平均）
    overall_score = (
        consistency_score * 0.3 +
        (1.0 - drift_rate) * 0.2 +  # ドリフトが低いほど良い
        insight_density * 0.3 +
        (improvement_trend + 1.0) / 2.0 * 0.2  # -1.0-1.0を0.0-1.0に正規化
    )
    
    # Mini別・タスク別の統計
    mini_stats = _calculate_mini_statistics(logs)
    task_stats = _calculate_task_statistics(logs)
    
    return {
        "status": "ok",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "period_days": days,
        "total_logs": len(logs),
        "scores": {
            "consistency_score": round(consistency_score, 3),
            "drift_rate": round(drift_rate, 3),
            "insight_density": round(insight_density, 3),
            "improvement_trend": round(improvement_trend, 3),
            "overall_score": round(overall_score, 3)
        },
        "statistics": {
            "mini_stats": mini_stats,
            "task_stats": task_stats
        }
    }


# ====== ヘルパー関数 ======

def _is_success_outcome(outcome: Any) -> bool:
    """outcomeが成功かどうかを判定"""
    if outcome is None:
        return False
    
    if isinstance(outcome, dict):
        status = outcome.get("status", "")
        if isinstance(status, str):
            return "success" in status.lower() or "ok" in status.lower()
    elif isinstance(outcome, str):
        outcome_lower = outcome.lower()
        return "success" in outcome_lower or "ok" in outcome_lower or "+" in outcome_lower
    
    return False


def _calculate_decision_distribution(decisions: List[Any]) -> Dict[str, float]:
    """決定の分布を計算"""
    dist = defaultdict(int)
    for decision in decisions:
        key = str(decision)[:50]  # 長すぎる場合は切り詰め
        dist[key] += 1
    
    total = len(decisions)
    return {k: v / total for k, v in dist.items()}


def _calculate_distribution_drift(dist1: Dict[str, float], dist2: Dict[str, float]) -> float:
    """2つの分布の差を計算（簡易版Jensen-Shannon divergence）"""
    all_keys = set(dist1.keys()) | set(dist2.keys())
    if not all_keys:
        return 0.0
    
    drift = 0.0
    for key in all_keys:
        p1 = dist1.get(key, 0.0)
        p2 = dist2.get(key, 0.0)
        drift += abs(p1 - p2)
    
    return drift / 2.0  # 0.0-1.0の範囲に正規化


def _calculate_success_rate(logs: List[Dict[str, Any]]) -> float:
    """成功率を計算"""
    if not logs:
        return 0.0
    
    success_count = 0
    for log in logs:
        outcome = log.get("outcome")
        if _is_success_outcome(outcome):
            success_count += 1
    
    return success_count / len(logs) if logs else 0.0


def _calculate_mini_statistics(logs: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Mini別の統計を計算"""
    mini_groups = defaultdict(list)
    for log in logs:
        mini = log.get("mini", "Unknown")
        mini_groups[mini].append(log)
    
    stats = {}
    for mini, mini_logs in mini_groups.items():
        stats[mini] = {
            "count": len(mini_logs),
            "success_rate": round(_calculate_success_rate(mini_logs), 3),
            "avg_insight": round(calculate_insight_density(mini_logs), 3)
        }
    
    return stats


def _calculate_task_statistics(logs: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """タスク別の統計を計算"""
    task_groups = defaultdict(list)
    for log in logs:
        task = log.get("task", "Unknown")
        task_groups[task].append(log)
    
    stats = {}
    for task, task_logs in task_groups.items():
        stats[task] = {
            "count": len(task_logs),
            "success_rate": round(_calculate_success_rate(task_logs), 3),
            "avg_insight": round(calculate_insight_density(task_logs), 3)
        }
    
    return stats

