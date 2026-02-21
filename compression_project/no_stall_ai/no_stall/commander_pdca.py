"""
commander_pdca.py
PDCA用メトリクス分析・チューニング候補生成ツール

reports/commander_cycles.jsonl を読み込んで、
統計情報の表示とチューニング候補の生成を行う。
"""

import json
import argparse
from pathlib import Path
from typing import Dict, Any, List, Optional
from collections import defaultdict


def load_metrics(limit: Optional[int] = None) -> List[Dict[str, Any]]:
    """
    commander_cycles.jsonl を読み込む
    
    Parameters
    ----------
    limit : Optional[int]
        末尾から読み込む件数（Noneの場合は全件）
    
    Returns
    -------
    List[Dict[str, Any]]
        メトリクスのリスト
    """
    reports_dir = Path(__file__).parent / "reports"
    jsonl_file = reports_dir / "commander_cycles.jsonl"
    
    if not jsonl_file.exists():
        print("PDCAログがありません")
        return []
    
    metrics = []
    with open(jsonl_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    metrics.append(json.loads(line))
                except json.JSONDecodeError as e:
                    print(f"Warning: JSON decode error: {e}")
                    continue
    
    # 末尾からlimit件だけ取得
    if limit is not None and limit > 0:
        metrics = metrics[-limit:]
    
    return metrics


def calculate_statistics(metrics: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    統計情報を計算
    
    Parameters
    ----------
    metrics : List[Dict[str, Any]]
        メトリクスのリスト
    
    Returns
    -------
    Dict[str, Any]
        統計情報
    """
    if not metrics:
        return {
            "total_records": 0,
            "success_rate": 0.0,
            "clarify_rate": 0.0,
            "clarify_used_rate": 0.0,
            "avg_clarify_loops": 0.0,
            "avg_commit_attempts": 0.0,
            "avg_elapsed_ms": 0.0,
            "mini_stats": {}
        }
    
    total = len(metrics)
    success_count = sum(1 for m in metrics if m.get("success", False))
    clarify_needed_count = sum(1 for m in metrics if m.get("clarify_needed_initial", False))
    clarify_used_count = sum(1 for m in metrics if m.get("clarify_used", False))
    
    total_clarify_loops = sum(m.get("clarify_loops", 0) for m in metrics)
    total_commit_attempts = sum(m.get("commit_attempts", 0) for m in metrics)
    total_elapsed_ms = sum(m.get("total_elapsed_ms", 0.0) for m in metrics)
    
    # Miniごとの統計
    mini_stats = defaultdict(lambda: {"success_count": 0, "error_count": 0, "scores": []})
    
    for m in metrics:
        clarify_mini = m.get("selected_clarify_mini")
        commit_mini = m.get("selected_commit_mini")
        success = m.get("success", False)
        
        # mini_scores_snapshotからスコアを取得
        mini_scores = m.get("mini_scores_snapshot", {})
        
        if clarify_mini:
            if success:
                mini_stats[clarify_mini]["success_count"] += 1
            else:
                mini_stats[clarify_mini]["error_count"] += 1
            if clarify_mini in mini_scores:
                mini_stats[clarify_mini]["scores"].append(mini_scores[clarify_mini])
        
        if commit_mini:
            if success:
                mini_stats[commit_mini]["success_count"] += 1
            else:
                mini_stats[commit_mini]["error_count"] += 1
            if commit_mini in mini_scores:
                mini_stats[commit_mini]["scores"].append(mini_scores[commit_mini])
    
    # Miniごとの統計を整理
    mini_stats_result = {}
    for mini_id, stats in mini_stats.items():
        scores = stats["scores"]
        recent_score = scores[-1] if scores else None
        mini_stats_result[mini_id] = {
            "success_count": stats["success_count"],
            "error_count": stats["error_count"],
            "recent_score": recent_score
        }
    
    return {
        "total_records": total,
        "success_rate": (success_count / total * 100) if total > 0 else 0.0,
        "clarify_rate": (clarify_needed_count / total * 100) if total > 0 else 0.0,
        "clarify_used_rate": (clarify_used_count / total * 100) if total > 0 else 0.0,
        "avg_clarify_loops": total_clarify_loops / total if total > 0 else 0.0,
        "avg_commit_attempts": total_commit_attempts / total if total > 0 else 0.0,
        "avg_elapsed_ms": total_elapsed_ms / total if total > 0 else 0.0,
        "mini_stats": mini_stats_result
    }


def print_summary(metrics: List[Dict[str, Any]]):
    """
    統計情報を標準出力に表示
    
    Parameters
    ----------
    metrics : List[Dict[str, Any]]
        メトリクスのリスト
    """
    stats = calculate_statistics(metrics)
    
    print("=" * 60)
    print("PDCA 統計情報")
    print("=" * 60)
    print(f"対象レコード数: {stats['total_records']}")
    print(f"success_rate: {stats['success_rate']:.2f}%")
    print(f"clarify_rate: {stats['clarify_rate']:.2f}%")
    print(f"clarify_used_rate: {stats['clarify_used_rate']:.2f}%")
    print(f"avg_clarify_loops: {stats['avg_clarify_loops']:.2f}")
    print(f"avg_commit_attempts: {stats['avg_commit_attempts']:.2f}")
    print(f"avg_elapsed_ms: {stats['avg_elapsed_ms']:.2f} ms")
    print()
    print("Miniごとの成績:")
    print("-" * 60)
    
    if stats['mini_stats']:
        for mini_id, mini_stat in sorted(stats['mini_stats'].items()):
            success_count = mini_stat['success_count']
            error_count = mini_stat['error_count']
            recent_score = mini_stat['recent_score']
            total = success_count + error_count
            success_rate = (success_count / total * 100) if total > 0 else 0.0
            
            score_str = f" (score: {recent_score})" if recent_score is not None else ""
            print(f"  {mini_id}:")
            print(f"    success_count: {success_count} / error_count: {error_count} (success_rate: {success_rate:.2f}%){score_str}")
    else:
        print("  Mini統計データがありません")
    
    print("=" * 60)


def generate_suggestions(metrics: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    チューニング候補を生成
    
    Parameters
    ----------
    metrics : List[Dict[str, Any]]
        メトリクスのリスト
    
    Returns
    -------
    Dict[str, Any]
        チューニング候補と推奨パラメータ
    """
    stats = calculate_statistics(metrics)
    recommendations = []
    derived_params = {}
    
    if stats['total_records'] == 0:
        return {
            "recommendations": ["データが不足しています"],
            "derived_params": {}
        }
    
    # 1. Clarify率が高く、成功率が低い場合
    if stats['clarify_rate'] > 70.0 and stats['success_rate'] < 90.0:
        recommendations.append({
            "type": "clarify_threshold_too_strict",
            "message": "Clarifyの判定が厳しすぎる可能性があります → 閾値を少し緩める",
            "clarify_rate": stats['clarify_rate'],
            "success_rate": stats['success_rate']
        })
    
    # 2. Clarify率が低く、エラーが多い場合
    error_rate = 100.0 - stats['success_rate']
    if stats['clarify_rate'] < 30.0 and error_rate > 20.0:
        recommendations.append({
            "type": "clarify_threshold_too_loose",
            "message": "Clarifyが不足している可能性があります → Clarify閾値を厳しくする",
            "clarify_rate": stats['clarify_rate'],
            "error_rate": error_rate
        })
    
    # 3. Commit再試行回数が多い場合
    if stats['avg_commit_attempts'] > 1.5:
        recommendations.append({
            "type": "commit_retry_issue",
            "message": "Commit再試行回数が多い → Commit再試行ロジックやMini選択ロジックの見直し",
            "avg_commit_attempts": stats['avg_commit_attempts']
        })
    
    # 4. 特定のMiniのエラーが集中している場合
    mini_stats = stats['mini_stats']
    for mini_id, mini_stat in mini_stats.items():
        total = mini_stat['success_count'] + mini_stat['error_count']
        if total >= 5:  # 最低5件以上のデータがある場合
            error_rate = (mini_stat['error_count'] / total * 100) if total > 0 else 0.0
            if error_rate > 50.0:  # エラー率が50%以上
                recommendations.append({
                    "type": "mini_error_concentration",
                    "message": f"Mini '{mini_id}' のエラーが集中しています → scoreを低めに設定 / 隔離 / 要調査",
                    "mini_id": mini_id,
                    "error_count": mini_stat['error_count'],
                    "success_count": mini_stat['success_count'],
                    "error_rate": error_rate
                })
    
    # 5. Clarifyループが多すぎる場合
    if stats['avg_clarify_loops'] > 3.0:
        recommendations.append({
            "type": "clarify_loops_too_many",
            "message": "Clarifyループ回数が多い → max_clarify_loopsの見直し",
            "avg_clarify_loops": stats['avg_clarify_loops']
        })
    
    # 推奨パラメータの計算
    # max_clarify_loopsの推奨値（現在の平均値 + 1、最大5）
    suggested_max_clarify_loops = min(int(stats['avg_clarify_loops']) + 1, 5)
    if suggested_max_clarify_loops < 3:
        suggested_max_clarify_loops = 3
    
    # commit_retry_limitの推奨値（現在の平均値 + 1、最大3）
    suggested_commit_retry_limit = min(int(stats['avg_commit_attempts']) + 1, 3)
    if suggested_commit_retry_limit < 2:
        suggested_commit_retry_limit = 2
    
    derived_params = {
        "suggested_max_clarify_loops": suggested_max_clarify_loops,
        "suggested_commit_retry_limit": suggested_commit_retry_limit
    }
    
    if not recommendations:
        recommendations.append({
            "type": "no_issues",
            "message": "特に問題は見つかりませんでした"
        })
    
    return {
        "recommendations": recommendations,
        "derived_params": derived_params
    }


def save_suggestions(suggestions: Dict[str, Any]):
    """
    チューニング候補をJSONファイルに保存
    
    Parameters
    ----------
    suggestions : Dict[str, Any]
        チューニング候補
    """
    reports_dir = Path(__file__).parent / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    
    output_file = reports_dir / "commander_tuning_suggest.json"
    
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(suggestions, f, ensure_ascii=False, indent=2)
    
    print(f"チューニング候補を保存しました: {output_file}")


def main():
    """メイン関数"""
    parser = argparse.ArgumentParser(
        description="PDCA用メトリクス分析・チューニング候補生成ツール"
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="統計情報を標準出力に表示"
    )
    parser.add_argument(
        "--suggest",
        action="store_true",
        help="チューニング候補をJSONとして出力 & ファイル保存"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=200,
        help="末尾から読み込む件数（デフォルト: 200）"
    )
    
    args = parser.parse_args()
    
    # オプションが指定されていない場合はヘルプを表示
    if not args.summary and not args.suggest:
        parser.print_help()
        return
    
    # メトリクスを読み込む
    metrics = load_metrics(limit=args.limit if args.limit > 0 else None)
    
    if not metrics:
        print("PDCAログがありません")
        return
    
    # --summaryオプション
    if args.summary:
        print_summary(metrics)
    
    # --suggestオプション
    if args.suggest:
        suggestions = generate_suggestions(metrics)
        
        # JSONとして標準出力に表示
        print("\n" + "=" * 60)
        print("チューニング候補")
        print("=" * 60)
        print(json.dumps(suggestions, ensure_ascii=False, indent=2))
        
        # ファイルに保存
        save_suggestions(suggestions)


if __name__ == "__main__":
    main()
















