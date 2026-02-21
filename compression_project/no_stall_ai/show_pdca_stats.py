"""
show_pdca_stats.py
PDCAログの統計を表示するスクリプト

- Commander ELO推移
- Mini別成功率
- 異常発生率
- Commander人格別の勝率
"""
import json
from pathlib import Path
from typing import Dict, List, Any
from collections import defaultdict
from datetime import datetime

def load_logs(log_path: Path) -> List[Dict[str, Any]]:
    """JSONLログを読み込む"""
    if not log_path.exists():
        return []
    
    logs = []
    for line in log_path.read_text(encoding="utf-8").strip().split("\n"):
        if line.strip():
            try:
                logs.append(json.loads(line))
            except:
                pass
    return logs

def analyze_execution_logs(logs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Executionログを分析"""
    stats = {
        "total": len(logs),
        "by_commander": defaultdict(int),
        "by_personality": defaultdict(int),
        "by_op": defaultdict(int),
        "residual_stats": {
            "total": 0,
            "sum": 0.0,
            "min": float("inf"),
            "max": 0.0,
        },
        "weight_stats": {
            "total": 0,
            "sum": 0.0,
            "min": float("inf"),
            "max": 0.0,
        },
    }
    
    for log in logs:
        commander = log.get("commander_id", "unknown")
        personality = log.get("personality", "unknown")
        op = log.get("op", "unknown")
        residual = log.get("residual", 0.0)
        weight = log.get("final_weight", 0.0)
        
        stats["by_commander"][commander] += 1
        stats["by_personality"][personality] += 1
        stats["by_op"][op] += 1
        
        if residual is not None:
            stats["residual_stats"]["total"] += 1
            stats["residual_stats"]["sum"] += residual
            stats["residual_stats"]["min"] = min(stats["residual_stats"]["min"], residual)
            stats["residual_stats"]["max"] = max(stats["residual_stats"]["max"], residual)
        
        if weight is not None:
            stats["weight_stats"]["total"] += 1
            stats["weight_stats"]["sum"] += weight
            stats["weight_stats"]["min"] = min(stats["weight_stats"]["min"], weight)
            stats["weight_stats"]["max"] = max(stats["weight_stats"]["max"], weight)
    
    return stats

def analyze_evaluation_logs(logs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Evaluationログを分析"""
    stats = {
        "total": len(logs),
        "by_commander": defaultdict(lambda: {"count": 0, "score_sum": 0.0, "anomaly_count": 0}),
        "by_response_quality": defaultdict(int),
        "by_residual_quality": defaultdict(int),
        "anomaly_rate": 0.0,
        "average_score": 0.0,
    }
    
    total_score = 0.0
    anomaly_count = 0
    
    for log in logs:
        commander = log.get("commander_id", "unknown")
        score = log.get("score", 0.0)
        anomaly = log.get("anomaly", False)
        response_quality = log.get("response_quality", "unknown")
        residual_quality = log.get("residual_quality", "unknown")
        
        stats["by_commander"][commander]["count"] += 1
        stats["by_commander"][commander]["score_sum"] += score
        if anomaly:
            stats["by_commander"][commander]["anomaly_count"] += 1
        
        stats["by_response_quality"][response_quality] += 1
        stats["by_residual_quality"][residual_quality] += 1
        
        total_score += score
        if anomaly:
            anomaly_count += 1
    
    if stats["total"] > 0:
        stats["average_score"] = total_score / stats["total"]
        stats["anomaly_rate"] = anomaly_count / stats["total"]
    
    return stats

def analyze_improvement_logs(logs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Improvementログを分析"""
    stats = {
        "total": len(logs),
        "by_commander": defaultdict(lambda: {
            "elo_adjustments": [],
            "bad_pattern_penalties": 0,
            "success_records": 0,
            "failure_records": 0,
        }),
        "total_adjustments": 0,
        "total_penalties": 0,
    }
    
    for log in logs:
        commander = log.get("commander_id", "unknown")
        actions = log.get("actions", [])
        
        for action in actions:
            action_type = action.get("type", "unknown")
            
            if action_type == "elo_adjustment":
                adjustment = action.get("adjustment", 0.0)
                stats["by_commander"][commander]["elo_adjustments"].append(adjustment)
                stats["total_adjustments"] += 1
            
            elif action_type == "bad_pattern_penalty":
                stats["by_commander"][commander]["bad_pattern_penalties"] += 1
                stats["total_penalties"] += 1
            
            elif action_type == "success_record":
                stats["by_commander"][commander]["success_records"] += 1
            
            elif action_type == "failure_record":
                stats["by_commander"][commander]["failure_records"] += 1
    
    return stats

def load_commander_stats() -> Dict[str, Any]:
    """Commander統計ファイルを読み込む"""
    stats_path = Path("no_stall/config/commander_stats.json")
    if not stats_path.exists():
        return {}
    
    try:
        return json.loads(stats_path.read_text(encoding="utf-8"))
    except:
        return {}

def print_summary(execution_stats, evaluation_stats, improvement_stats, commander_stats):
    """統計サマリーを表示"""
    print("\n" + "="*70)
    print("[PDCA] PDCAログ統計サマリー")
    print("="*70)
    
    # Execution統計
    print(f"\n[Executionログ] 総数: {execution_stats['total']}件")
    print(f"  Commander別:")
    for commander, count in sorted(execution_stats['by_commander'].items()):
        percentage = (count / execution_stats['total'] * 100) if execution_stats['total'] > 0 else 0
        print(f"    {commander}: {count}件 ({percentage:.1f}%)")
    
    print(f"  Personality別:")
    for personality, count in sorted(execution_stats['by_personality'].items()):
        percentage = (count / execution_stats['total'] * 100) if execution_stats['total'] > 0 else 0
        print(f"    {personality}: {count}件 ({percentage:.1f}%)")
    
    if execution_stats['residual_stats']['total'] > 0:
        avg_residual = execution_stats['residual_stats']['sum'] / execution_stats['residual_stats']['total']
        print(f"  残差: 平均={avg_residual:.4f}, 最小={execution_stats['residual_stats']['min']:.4f}, 最大={execution_stats['residual_stats']['max']:.4f}")
    
    # Evaluation統計
    print(f"\n[Evaluationログ] 総数: {evaluation_stats['total']}件")
    print(f"  平均スコア: {evaluation_stats['average_score']:.3f}")
    print(f"  異常発生率: {evaluation_stats['anomaly_rate']*100:.1f}%")
    
    print(f"  Commander別評価:")
    for commander, data in sorted(evaluation_stats['by_commander'].items()):
        if data['count'] > 0:
            avg_score = data['score_sum'] / data['count']
            anomaly_rate = data['anomaly_count'] / data['count']
            print(f"    {commander}: 平均スコア={avg_score:.3f}, 異常率={anomaly_rate*100:.1f}% ({data['count']}件)")
    
    print(f"  Response品質:")
    for quality, count in sorted(evaluation_stats['by_response_quality'].items()):
        percentage = (count / evaluation_stats['total'] * 100) if evaluation_stats['total'] > 0 else 0
        print(f"    {quality}: {count}件 ({percentage:.1f}%)")
    
    # Improvement統計
    print(f"\n[Improvementログ] 総数: {improvement_stats['total']}件")
    print(f"  ELO調整: {improvement_stats['total_adjustments']}回")
    print(f"  BADPatternペナルティ: {improvement_stats['total_penalties']}回")
    
    print(f"  Commander別改善:")
    for commander, data in sorted(improvement_stats['by_commander'].items()):
        if data['elo_adjustments']:
            avg_adjustment = sum(data['elo_adjustments']) / len(data['elo_adjustments'])
            total_adjustment = sum(data['elo_adjustments'])
            print(f"    {commander}: ELO調整平均={avg_adjustment:+.2f}, 合計={total_adjustment:+.2f} ({len(data['elo_adjustments'])}回)")
            print(f"              成功記録={data['success_records']}, 失敗記録={data['failure_records']}")
            if data['bad_pattern_penalties'] > 0:
                print(f"              BADPatternペナルティ={data['bad_pattern_penalties']}回")
    
    # Commander ELO統計
    if commander_stats:
        print(f"\n[Commander ELO統計]")
        for commander, stats in sorted(commander_stats.items()):
            elo = stats.get('elo_rating', 0.0)
            success = stats.get('success_count', 0)
            failure = stats.get('failure_count', 0)
            total = success + failure
            rate = (success / total * 100) if total > 0 else 0.0
            print(f"  {commander}: ELO={elo:.1f}, 成功率={rate:.1f}% ({success}/{total})")
    
    print("\n" + "="*70 + "\n")

def main():
    """メイン処理"""
    execution_logs = load_logs(Path("logs/pdca/execution.jsonl"))
    evaluation_logs = load_logs(Path("logs/pdca/evaluation.jsonl"))
    improvement_logs = load_logs(Path("logs/pdca/improvement.jsonl"))
    commander_stats = load_commander_stats()
    
    execution_stats = analyze_execution_logs(execution_logs)
    evaluation_stats = analyze_evaluation_logs(evaluation_logs)
    improvement_stats = analyze_improvement_logs(improvement_logs)
    
    print_summary(execution_stats, evaluation_stats, improvement_stats, commander_stats)

if __name__ == "__main__":
    main()

