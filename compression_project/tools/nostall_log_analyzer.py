"""
nostall_log_analyzer.py
既存ログ（tests/logs や reports など）から統計と改善提案を出す Log Analyzer

使用方法:
    python tools/nostall_log_analyzer.py
    python tools/nostall_log_analyzer.py --log-dir tests/logs
"""
import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple


# プロジェクトルートのパス
BASE = Path(__file__).resolve().parents[1]  # compression_project

# デフォルトのログディレクトリ
DEFAULT_LOG_DIRS = [
    BASE / "tests" / "logs",
    BASE / "logs",
    BASE / "no_stall_ai" / "no_stall" / "reports"
]


def parse_jsonl(filepath: Path) -> List[Dict[str, Any]]:
    """
    JSONL ファイルをパース
    
    Parameters
    ----------
    filepath : Path
        ファイルパス
    
    Returns
    -------
    List[Dict[str, Any]]
        パースされたデータのリスト
    """
    events = []
    
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    events.append(data)
                except json.JSONDecodeError:
                    continue
    except Exception:
        pass
    
    return events


def parse_json_array(filepath: Path) -> List[Dict[str, Any]]:
    """
    JSON 配列ファイルをパース
    
    Parameters
    ----------
    filepath : Path
        ファイルパス
    
    Returns
    -------
    List[Dict[str, Any]]
        パースされたデータのリスト
    """
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
            elif isinstance(data, dict):
                return [data]
            else:
                return []
    except Exception:
        return []


def parse_csv(filepath: Path) -> List[Dict[str, Any]]:
    """
    CSV ファイルをパース
    
    Parameters
    ----------
    filepath : Path
        ファイルパス
    
    Returns
    -------
    List[Dict[str, Any]]
        パースされたデータのリスト
    """
    events = []
    
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                events.append(row)
    except Exception:
        pass
    
    return events


def collect_events(log_dirs: List[Path]) -> List[Dict[str, Any]]:
    """
    ログディレクトリからイベントを収集
    
    Parameters
    ----------
    log_dirs : List[Path]
        ログディレクトリのリスト
    
    Returns
    -------
    List[Dict[str, Any]]
        収集されたイベントのリスト
    """
    all_events = []
    
    for log_dir in log_dirs:
        if not log_dir.exists():
            continue
        
        # JSONL ファイル
        for jsonl_file in log_dir.glob("*.jsonl"):
            events = parse_jsonl(jsonl_file)
            all_events.extend(events)
        
        # JSON ファイル
        for json_file in log_dir.glob("*.json"):
            if json_file.name.endswith(".jsonl"):
                continue
            events = parse_json_array(json_file)
            all_events.extend(events)
        
        # CSV ファイル
        for csv_file in log_dir.glob("*.csv"):
            events = parse_csv(csv_file)
            all_events.extend(events)
    
    return all_events


def analyze_events(events: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    イベントを分析
    
    Parameters
    ----------
    events : List[Dict[str, Any]]
        イベントのリスト
    
    Returns
    -------
    Dict[str, Any]
        分析結果
    """
    if not events:
        return {
            "total": 0,
            "success": 0,
            "failure": 0,
            "status_counts": {},
            "error_types": {},
            "latencies": [],
            "resolved_at_distribution": {}
        }
    
    total = len(events)
    success = 0
    failure = 0
    status_counts = defaultdict(int)
    error_types = defaultdict(int)
    latencies = []
    resolved_at_distribution = defaultdict(int)
    
    for event in events:
        # status の取得（複数の形式に対応）
        status = None
        
        if "status" in event:
            status = event["status"]
        elif "data" in event and isinstance(event["data"], dict):
            status = event["data"].get("status")
        
        if status:
            status_counts[status] += 1
            
            if status == "ok":
                success += 1
            else:
                failure += 1
        
        # error の取得
        error = None
        if "error" in event:
            error = event["error"]
        elif "error_type" in event:
            error = event["error_type"]
        elif "data" in event and isinstance(event["data"], dict):
            error = event["data"].get("error") or event["data"].get("error_type")
        
        if error:
            error_str = str(error).lower()
            if "timeout" in error_str:
                error_types["timeout"] += 1
            elif "connection" in error_str or "unreachable" in error_str:
                error_types["connection_error"] += 1
            elif "mini" in error_str and "unavailable" in error_str:
                error_types["mini_unavailable"] += 1
            else:
                error_types["other"] += 1
        
        # latency の取得
        latency = None
        if "latency" in event:
            latency = event["latency"]
        elif "elapsed_ms" in event:
            latency = event["elapsed_ms"] / 1000.0  # ms を秒に変換
        elif "total_elapsed_ms" in event:
            latency = event["total_elapsed_ms"] / 1000.0
        elif "data" in event and isinstance(event["data"], dict):
            latency = event["data"].get("latency") or event["data"].get("elapsed_ms")
            if latency and isinstance(latency, (int, float)) and latency > 1000:
                latency = latency / 1000.0
        
        if latency and isinstance(latency, (int, float)):
            latencies.append(float(latency))
        
        # resolved_at の取得
        resolved_at = None
        if "resolved_at" in event:
            resolved_at = event["resolved_at"]
        elif "data" in event and isinstance(event["data"], dict):
            resolved_at = event["data"].get("resolved_at")
        
        if resolved_at:
            resolved_at_distribution[resolved_at] += 1
    
    return {
        "total": total,
        "success": success,
        "failure": failure,
        "status_counts": dict(status_counts),
        "error_types": dict(error_types),
        "latencies": latencies,
        "resolved_at_distribution": dict(resolved_at_distribution)
    }


def generate_recommendations(analysis: Dict[str, Any]) -> List[str]:
    """
    改善提案を生成
    
    Parameters
    ----------
    analysis : Dict[str, Any]
        分析結果
    
    Returns
    -------
    List[str]
        改善提案のリスト
    """
    recommendations = []
    
    total = analysis["total"]
    success = analysis["success"]
    failure = analysis["failure"]
    
    if total == 0:
        return ["ログデータがありません"]
    
    failure_rate = failure / total if total > 0 else 0.0
    error_types = analysis["error_types"]
    latencies = analysis["latencies"]
    resolved_at_distribution = analysis["resolved_at_distribution"]
    
    # 失敗率チェック
    if failure_rate > 0.05:  # 5% 超え
        recommendations.append(
            f"失敗率が {failure_rate*100:.1f}% → リトライ回数増やす/timeout 延長を検討"
        )
    
    # タイムアウト系エラー
    timeout_count = error_types.get("timeout", 0)
    if timeout_count > 0:
        recommendations.append(
            f"timeout 系エラーが {timeout_count} 件 → API側 or ネットワーク負荷を疑う"
        )
    
    # レイテンシチェック
    if latencies:
        avg_latency = sum(latencies) / len(latencies)
        max_latency = max(latencies)
        
        if avg_latency > 2.0:
            recommendations.append(
                f"レイテンシ平均が {avg_latency:.2f}秒 → commander / relay の timeout_sec を +0.5〜1.0 秒検討"
            )
    
    # Mini unavailable エラー
    mini_unavailable_count = error_types.get("mini_unavailable", 0)
    if mini_unavailable_count > 0:
        recommendations.append(
            f"mini_unavailable → Mini Heartbeat の間隔と再起動ロジックの確認"
        )
    
    # Meta レベルでよく止まっている場合
    meta_count = resolved_at_distribution.get("meta", 0)
    total_resolved = sum(resolved_at_distribution.values())
    if total_resolved > 0:
        meta_rate = meta_count / total_resolved
        if meta_rate > 0.3:  # 30% 超え
            recommendations.append(
                f"meta レベルでよく止まっている ({meta_rate*100:.1f}%) → RelayManager のL1/L2 パラメータを見直し"
            )
    
    # 全体成功率
    if failure_rate > 0.02:  # 2% 超え
        recommendations.append(
            f"全体成功率 {success/total*100:.1f}% → PoC 用には許容範囲だが、商用利用を見据えるなら 98%以上を目標にチューニング推奨"
        )
    
    return recommendations


def print_report(analysis: Dict[str, Any], log_dirs: List[Path], recommendations: List[str]):
    """
    レポートを表示
    
    Parameters
    ----------
    analysis : Dict[str, Any]
        分析結果
    log_dirs : List[Path]
        ログディレクトリのリスト
    recommendations : List[str]
        改善提案のリスト
    """
    print("=" * 60)
    print("=== NoStall Log Analyzer ===")
    print("=" * 60)
    print()
    
    # 対象ディレクトリ
    print("対象ログディレクトリ:")
    for log_dir in log_dirs:
        if log_dir.exists():
            print(f"  - {log_dir}")
    print()
    
    # 集計結果
    print("[集計結果]")
    total = analysis["total"]
    success = analysis["success"]
    failure = analysis["failure"]
    
    if total == 0:
        print("  （データなし）")
        print()
        print("=" * 60)
        return
    
    print(f"- 総イベント数: {total}")
    print(f"- 成功: {success} ({success/total*100:.1f}%)")
    print(f"- 失敗: {failure} ({failure/total*100:.1f}%)")
    print()
    
    # エラーTOP3
    error_types = analysis["error_types"]
    if error_types:
        print("[エラーTOP3]")
        sorted_errors = sorted(error_types.items(), key=lambda x: x[1], reverse=True)
        for i, (error_type, count) in enumerate(sorted_errors[:3], 1):
            print(f"{i}) {error_type}: {count} 件")
        print()
    
    # レイテンシ
    latencies = analysis["latencies"]
    if latencies:
        avg_latency = sum(latencies) / len(latencies)
        max_latency = max(latencies)
        print("[レイテンシ]")
        print(f"- 平均: {avg_latency:.2f}s")
        print(f"- 最大: {max_latency:.2f}s")
        print()
    
    # 解決レベル分布
    resolved_at_distribution = analysis["resolved_at_distribution"]
    if resolved_at_distribution:
        print("[解決レベル分布]")
        for level, count in sorted(resolved_at_distribution.items(), key=lambda x: x[1], reverse=True):
            print(f"- {level}: {count} 回")
        print()
    
    # 改善提案
    if recommendations:
        print("[改善提案]")
        for i, rec in enumerate(recommendations, 1):
            print(f"- {rec}")
    else:
        print("[改善提案]")
        print("- 特に問題は見つかりませんでした")
    
    print()
    print("=" * 60)


def main():
    """メイン関数"""
    parser = argparse.ArgumentParser(
        description="既存ログから統計と改善提案を出す Log Analyzer"
    )
    
    parser.add_argument(
        "--log-dir",
        type=str,
        action="append",
        help="ログディレクトリ（複数指定可能）"
    )
    
    args = parser.parse_args()
    
    # ログディレクトリの決定
    if args.log_dir:
        log_dirs = [Path(d) for d in args.log_dir]
    else:
        log_dirs = DEFAULT_LOG_DIRS
    
    # 存在確認
    existing_dirs = [d for d in log_dirs if d.exists()]
    
    if not existing_dirs:
        print("⚠️  警告: ログディレクトリが見つかりません")
        print("対象ディレクトリ:")
        for log_dir in log_dirs:
            print(f"  - {log_dir}")
        sys.exit(0)
    
    # イベント収集
    print("ログファイルを読み込み中...")
    events = collect_events(existing_dirs)
    
    if not events:
        print("⚠️  警告: ログデータが見つかりませんでした")
        sys.exit(0)
    
    # 分析
    print(f"{len(events)} 件のイベントを分析中...")
    analysis = analyze_events(events)
    
    # 改善提案生成
    recommendations = generate_recommendations(analysis)
    
    # レポート表示
    print_report(analysis, existing_dirs, recommendations)


if __name__ == "__main__":
    main()














