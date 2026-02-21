"""
stress_test_runner.py
NoStall Commander API のストレステストランナー

接続確認・導通チェック・ストレステスト・フェイルオーバーテストを実行する。

使用方法:
    python tests/stress_test_runner.py connectivity --count 10 --base-url http://127.0.0.1:8200
    python tests/stress_test_runner.py relay --count 20 --timeout 5.0
    python tests/stress_test_runner.py chaos --count 5
"""
import argparse
import csv
import json
import os
import requests
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List
from collections import defaultdict


# デフォルト設定
DEFAULT_BASE_URL = "http://127.0.0.1:8200/commander"
DEFAULT_CONNECTIVITY_TIMEOUT = 3.0
DEFAULT_RELAY_TIMEOUT = 4.0
DEFAULT_COUNT = 10

# ログディレクトリ
LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)


def log(message: str, level: str = "INFO"):
    """
    ログ出力
    
    Parameters
    ----------
    message : str
        ログメッセージ
    level : str
        ログレベル（デフォルト: "INFO"）
    """
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] [{level}] {message}")


def collect_failure_patterns(results: List[Dict[str, Any]]) -> Dict[str, int]:
    """
    失敗パターンを収集
    
    Parameters
    ----------
    results : List[Dict[str, Any]]
        テスト結果のリスト
    
    Returns
    -------
    Dict[str, int]
        失敗パターンとそのカウント
    """
    patterns = defaultdict(int)
    
    for result in results:
        status = result.get("status", "unknown")
        error = result.get("error", "")
        
        if status == "timeout":
            patterns["timeout"] += 1
        elif status == "connection_error":
            patterns["connection_error"] += 1
        elif status == "error":
            if "timeout" in error.lower():
                patterns["timeout"] += 1
            elif "connection" in error.lower() or "unreachable" in error.lower():
                patterns["connection_error"] += 1
            else:
                patterns["status_error"] += 1
        elif status not in ("ok", "partial"):
            patterns["status_error"] += 1
    
    return dict(patterns)


def save_results(
    test_name: str,
    results: Dict[str, Any],
    format: str = "json"
) -> Path:
    """
    テスト結果をファイルに保存
    
    Parameters
    ----------
    test_name : str
        テスト名
    results : Dict[str, Any]
        テスト結果
    format : str
        保存形式（"json" または "csv"）
    
    Returns
    -------
    Path
        保存されたファイルのパス
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    if format == "json":
        filename = f"{test_name}_{timestamp}.json"
        filepath = LOG_DIR / filename
        
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        
        log(f"結果を JSON 形式で保存しました: {filepath}")
    
    elif format == "csv":
        filename = f"{test_name}_{timestamp}.csv"
        filepath = LOG_DIR / filename
        
        # CSV 形式で保存（簡易版）
        with open(filepath, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            
            # ヘッダー
            writer.writerow(["iteration", "status", "error", "timestamp"])
            
            # データ
            for result in results.get("results", []):
                writer.writerow([
                    result.get("iteration", ""),
                    result.get("status", ""),
                    result.get("error", ""),
                    datetime.now().isoformat()
                ])
        
        log(f"結果を CSV 形式で保存しました: {filepath}")
    
    return filepath


def connectivity_stress_test(
    base_url: str = DEFAULT_BASE_URL,
    count: int = DEFAULT_COUNT,
    timeout: float = DEFAULT_CONNECTIVITY_TIMEOUT
) -> Dict[str, Any]:
    """
    ConnectivityCheck の連続テスト
    
    Parameters
    ----------
    base_url : str
        ベースURL
    count : int
        テスト回数
    timeout : float
        タイムアウト（秒）
    
    Returns
    -------
    Dict[str, Any]
        テスト結果サマリー
    """
    log("=" * 60)
    log("ConnectivityCheck 連続テスト開始")
    log(f"ベースURL: {base_url}")
    log(f"テスト回数: {count}回")
    log(f"タイムアウト: {timeout}秒")
    log("=" * 60)
    
    success_count = 0
    failure_count = 0
    results = []
    
    for i in range(1, count + 1):
        try:
            log(f"[{i}/{count}] Connectivity Check 実行中...")
            resp = requests.get(
                f"{base_url}/connectivity",
                timeout=timeout
            )
            resp.encoding = "utf-8"
            resp.raise_for_status()
            data = resp.json()
            
            status = data.get("status", "unknown")
            total_minis = data.get("total_minis", 0)
            available_minis = data.get("available_minis", 0)
            failed_minis = data.get("failed_minis", 0)
            
            if status == "ok":
                success_count += 1
                log(f"  ✅ 成功: {available_minis}/{total_minis} minis available")
            elif status == "partial":
                success_count += 1
                log(f"  ⚠️  部分成功: {available_minis}/{total_minis} minis available, {failed_minis} failed")
            else:
                failure_count += 1
                error_summary = data.get("error_summary", "Unknown error")
                log(f"  ❌ 失敗: {error_summary}")
            
            results.append({
                "iteration": i,
                "status": status,
                "total_minis": total_minis,
                "available_minis": available_minis,
                "failed_minis": failed_minis,
                "timestamp": datetime.now().isoformat()
            })
            
        except requests.exceptions.Timeout:
            failure_count += 1
            log(f"  ❌ タイムアウト ({timeout}秒)")
            results.append({
                "iteration": i,
                "status": "timeout",
                "error": "timeout",
                "timestamp": datetime.now().isoformat()
            })
        except requests.exceptions.ConnectionError:
            failure_count += 1
            log(f"  ❌ 接続エラー: Commander API が起動していません")
            results.append({
                "iteration": i,
                "status": "connection_error",
                "error": "connection_error",
                "timestamp": datetime.now().isoformat()
            })
        except Exception as e:
            failure_count += 1
            log(f"  ❌ エラー: {e}")
            results.append({
                "iteration": i,
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            })
        
        # 少し待機（API負荷軽減）
        if i < count:
            time.sleep(0.1)
    
    # 失敗パターンの収集
    failure_patterns = collect_failure_patterns(results)
    
    log("=" * 60)
    log(f"ConnectivityCheck テスト完了: 成功={success_count}, 失敗={failure_count}")
    if failure_patterns:
        log("失敗パターン:")
        for pattern, count in failure_patterns.items():
            log(f"  {pattern}: {count}回")
    log("=" * 60)
    
    return {
        "test_name": "connectivity_stress_test",
        "base_url": base_url,
        "total": count,
        "success": success_count,
        "failure": failure_count,
        "failure_patterns": failure_patterns,
        "results": results,
        "timestamp": datetime.now().isoformat()
    }


def relay_stress_test(
    base_url: str = DEFAULT_BASE_URL,
    count: int = DEFAULT_COUNT,
    timeout: float = DEFAULT_RELAY_TIMEOUT,
    text: str = "負荷テスト中のメッセージです"
) -> Dict[str, Any]:
    """
    Relay のストレステスト
    
    Parameters
    ----------
    base_url : str
        ベースURL
    count : int
        テスト回数
    timeout : float
        タイムアウト（秒）
    text : str
        テスト用テキスト
    
    Returns
    -------
    Dict[str, Any]
        テスト結果サマリー
    """
    log("=" * 60)
    log("Relay ストレステスト開始")
    log(f"ベースURL: {base_url}")
    log(f"テスト回数: {count}回")
    log(f"タイムアウト: {timeout}秒")
    log("=" * 60)
    
    success_count = 0
    failure_count = 0
    resolved_at_counts = {}
    results = []
    
    test_payload = {
        "text": text,
        "operation": "summarize",
        "max_retries": 3
    }
    
    for i in range(1, count + 1):
        try:
            log(f"[{i}/{count}] Relay 実行中...")
            resp = requests.post(
                f"{base_url}/relay",
                json=test_payload,
                timeout=timeout
            )
            resp.encoding = "utf-8"
            resp.raise_for_status()
            data = resp.json()
            
            status = data.get("status", "unknown")
            resolved_at = data.get("resolved_at", "unknown")
            
            if status == "ok":
                success_count += 1
                resolved_at_counts[resolved_at] = resolved_at_counts.get(resolved_at, 0) + 1
                log(f"  ✅ 成功: resolved_at={resolved_at}")
            else:
                failure_count += 1
                message = data.get("message", "Unknown error")
                log(f"  ❌ 失敗: {message}")
            
            results.append({
                "iteration": i,
                "status": status,
                "resolved_at": resolved_at,
                "fallback": data.get("fallback", False),
                "used_strategy": data.get("used_strategy"),
                "selected_mini_ids": data.get("selected_mini_ids", []),
                "timestamp": datetime.now().isoformat()
            })
            
        except requests.exceptions.Timeout:
            failure_count += 1
            log(f"  ❌ タイムアウト ({timeout}秒)")
            results.append({
                "iteration": i,
                "status": "timeout",
                "error": "timeout",
                "timestamp": datetime.now().isoformat()
            })
        except requests.exceptions.ConnectionError:
            failure_count += 1
            log(f"  ❌ 接続エラー: Commander API が起動していません")
            results.append({
                "iteration": i,
                "status": "connection_error",
                "error": "connection_error",
                "timestamp": datetime.now().isoformat()
            })
        except Exception as e:
            failure_count += 1
            log(f"  ❌ エラー: {e}")
            results.append({
                "iteration": i,
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            })
        
        # 少し待機（API負荷軽減）
        if i < count:
            time.sleep(0.1)
    
    # 失敗パターンの収集
    failure_patterns = collect_failure_patterns(results)
    
    log("=" * 60)
    log(f"Relay ストレステスト完了: 成功={success_count}, 失敗={failure_count}")
    if resolved_at_counts:
        log("解決レベル分布:")
        for level, count in resolved_at_counts.items():
            log(f"  {level}: {count}回")
    if failure_patterns:
        log("失敗パターン:")
        for pattern, count in failure_patterns.items():
            log(f"  {pattern}: {count}回")
    log("=" * 60)
    
    return {
        "test_name": "relay_stress_test",
        "base_url": base_url,
        "total": count,
        "success": success_count,
        "failure": failure_count,
        "resolved_at_distribution": resolved_at_counts,
        "failure_patterns": failure_patterns,
        "results": results,
        "timestamp": datetime.now().isoformat()
    }


def chaos_test(
    base_url: str = DEFAULT_BASE_URL,
    count: int = 5,
    timeout: float = DEFAULT_RELAY_TIMEOUT,
    scenario: str = "clarify_mini"
) -> Dict[str, Any]:
    """
    Chaos テスト（ユーザーが手動で障害を発生させるテスト）
    
    Parameters
    ----------
    base_url : str
        ベースURL
    count : int
        テスト回数
    timeout : float
        タイムアウト（秒）
    scenario : str
        シナリオ（"clarify_mini" | "commit_mini" | "hub"）
    
    Returns
    -------
    Dict[str, Any]
        テスト結果サマリー
    """
    log("=" * 60)
    log("Chaos テスト開始")
    log(f"シナリオ: {scenario}")
    log(f"テスト回数: {count}回")
    log("=" * 60)
    log("")
    
    # シナリオに応じたプロンプトメッセージ
    scenario_messages = {
        "clarify_mini": "⚠️  重要: ClarifyMini を停止してから Enter キーを押してください。",
        "commit_mini": "⚠️  重要: CommitMini を停止してから Enter キーを押してください。",
        "hub": "⚠️  重要: Hub API を停止してから Enter キーを押してください。",
    }
    
    message = scenario_messages.get(scenario, "⚠️  重要: 準備ができたら Enter キーを押してください。")
    log(message)
    log("")
    
    input(">>> Enter キーを押して続行...")
    
    log("")
    log("Chaos テストを開始します...")
    log("")
    
    success_count = 0
    failure_count = 0
    resolved_at_counts = {}
    results = []
    
    test_payload = {
        "text": "Chaos テスト中のメッセージです",
        "operation": "summarize",
        "max_retries": 3
    }
    
    for i in range(1, count + 1):
        try:
            log(f"[{i}/{count}] Relay 実行中（障害状態）...")
            
            # まず Connectivity Check を実行して状態確認
            try:
                connectivity_resp = requests.get(
                    f"{base_url}/connectivity",
                    timeout=timeout
                )
                connectivity_resp.encoding = "utf-8"
                connectivity_data = connectivity_resp.json()
                connectivity_status = connectivity_data.get("status", "unknown")
                failed_minis = connectivity_data.get("failed_minis", 0)
                total_minis = connectivity_data.get("total_minis", 0)
                available_minis = connectivity_data.get("available_minis", 0)
                log(f"  Connectivity: {connectivity_status}, Available: {available_minis}/{total_minis}, Failed: {failed_minis}")
            except Exception as e:
                log(f"  Connectivity Check エラー: {e}")
            
            # Relay を実行
            resp = requests.post(
                f"{base_url}/relay",
                json=test_payload,
                timeout=timeout
            )
            resp.encoding = "utf-8"
            resp.raise_for_status()
            data = resp.json()
            
            status = data.get("status", "unknown")
            resolved_at = data.get("resolved_at", "unknown")
            fallback = data.get("fallback", False)
            
            if status == "ok":
                success_count += 1
                resolved_at_counts[resolved_at] = resolved_at_counts.get(resolved_at, 0) + 1
                fallback_msg = " (fallback)" if fallback else ""
                log(f"  ✅ 成功: resolved_at={resolved_at}{fallback_msg}")
            else:
                failure_count += 1
                message = data.get("message", "Unknown error")
                log(f"  ❌ 失敗: {message}")
            
            # History を表示
            history = data.get("history", [])
            if history:
                log(f"  History ({len(history)} entries):")
                for entry in history:
                    level = entry.get("level", "unknown")
                    entry_status = entry.get("status", "unknown")
                    error = entry.get("error", "")
                    log(f"    - {level}: {entry_status}" + (f" ({error})" if error else ""))
            
            results.append({
                "iteration": i,
                "status": status,
                "resolved_at": resolved_at,
                "fallback": fallback,
                "history_count": len(history),
                "used_strategy": data.get("used_strategy"),
                "selected_mini_ids": data.get("selected_mini_ids", []),
                "timestamp": datetime.now().isoformat()
            })
            
        except requests.exceptions.Timeout:
            failure_count += 1
            log(f"  ❌ タイムアウト ({timeout}秒)")
            results.append({
                "iteration": i,
                "status": "timeout",
                "error": "timeout",
                "timestamp": datetime.now().isoformat()
            })
        except requests.exceptions.ConnectionError:
            failure_count += 1
            log(f"  ❌ 接続エラー: Commander API が起動していません")
            results.append({
                "iteration": i,
                "status": "connection_error",
                "error": "connection_error",
                "timestamp": datetime.now().isoformat()
            })
        except Exception as e:
            failure_count += 1
            log(f"  ❌ エラー: {e}")
            results.append({
                "iteration": i,
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            })
        
        # 少し待機（API負荷軽減）
        if i < count:
            time.sleep(0.2)
    
    # 失敗パターンの収集
    failure_patterns = collect_failure_patterns(results)
    
    log("=" * 60)
    log(f"Chaos テスト完了: 成功={success_count}, 失敗={failure_count}")
    if resolved_at_counts:
        log("解決レベル分布:")
        for level, count in resolved_at_counts.items():
            log(f"  {level}: {count}回")
    if failure_patterns:
        log("失敗パターン:")
        for pattern, count in failure_patterns.items():
            log(f"  {pattern}: {count}回")
    log("=" * 60)
    
    return {
        "test_name": "chaos_test",
        "scenario": scenario,
        "base_url": base_url,
        "total": count,
        "success": success_count,
        "failure": failure_count,
        "resolved_at_distribution": resolved_at_counts,
        "failure_patterns": failure_patterns,
        "results": results,
        "timestamp": datetime.now().isoformat()
    }


def main():
    """
    メイン関数: コマンドライン引数に基づいてテストを実行
    """
    parser = argparse.ArgumentParser(
        description="NoStall Commander API ストレステストランナー",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用例:
  %(prog)s connectivity --count 10
  %(prog)s relay --count 20 --timeout 5.0
  %(prog)s chaos --scenario clarify_mini --count 5
        """
    )
    
    parser.add_argument(
        "--base-url",
        type=str,
        default=DEFAULT_BASE_URL,
        help=f"Commander API のベースURL（デフォルト: {DEFAULT_BASE_URL}）"
    )
    
    parser.add_argument(
        "--timeout",
        type=float,
        default=None,
        help="タイムアウト（秒）。指定しない場合はデフォルト値を使用"
    )
    
    parser.add_argument(
        "--count",
        type=int,
        default=DEFAULT_COUNT,
        help=f"テスト回数（デフォルト: {DEFAULT_COUNT}）"
    )
    
    parser.add_argument(
        "--save-format",
        type=str,
        choices=["json", "csv", "both"],
        default="json",
        help="結果の保存形式（デフォルト: json）"
    )
    
    subparsers = parser.add_subparsers(dest="command", help="サブコマンド")
    
    # connectivity サブコマンド
    parser_connectivity = subparsers.add_parser(
        "connectivity",
        help="ConnectivityCheck の連続テスト"
    )
    parser_connectivity.add_argument(
        "--connectivity-timeout",
        type=float,
        default=DEFAULT_CONNECTIVITY_TIMEOUT,
        help=f"Connectivity タイムアウト（秒）（デフォルト: {DEFAULT_CONNECTIVITY_TIMEOUT}）"
    )
    
    # relay サブコマンド
    parser_relay = subparsers.add_parser(
        "relay",
        help="Relay のストレステスト"
    )
    parser_relay.add_argument(
        "--relay-timeout",
        type=float,
        default=DEFAULT_RELAY_TIMEOUT,
        help=f"Relay タイムアウト（秒）（デフォルト: {DEFAULT_RELAY_TIMEOUT}）"
    )
    parser_relay.add_argument(
        "--text",
        type=str,
        default="負荷テスト中のメッセージです",
        help="テスト用テキスト"
    )
    
    # chaos サブコマンド
    parser_chaos = subparsers.add_parser(
        "chaos",
        help="Chaos テスト（手動で障害を発生させるテスト）"
    )
    parser_chaos.add_argument(
        "--scenario",
        type=str,
        choices=["clarify_mini", "commit_mini", "hub"],
        default="clarify_mini",
        help="Chaos テストのシナリオ（デフォルト: clarify_mini）"
    )
    parser_chaos.add_argument(
        "--relay-timeout",
        type=float,
        default=DEFAULT_RELAY_TIMEOUT,
        help=f"Relay タイムアウト（秒）（デフォルト: {DEFAULT_RELAY_TIMEOUT}）"
    )
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    log("")
    log("=" * 60)
    log("NoStall Commander API ストレステストランナー")
    log("=" * 60)
    log("")
    
    # requests ライブラリの確認
    try:
        import requests
    except ImportError:
        log("❌ エラー: requests ライブラリがインストールされていません", "ERROR")
        log("   インストールコマンド: pip install requests", "ERROR")
        return
    
    result = None
    
    try:
        if args.command == "connectivity":
            timeout = args.connectivity_timeout if hasattr(args, "connectivity_timeout") else args.timeout or DEFAULT_CONNECTIVITY_TIMEOUT
            result = connectivity_stress_test(
                base_url=args.base_url,
                count=args.count,
                timeout=timeout
            )
        
        elif args.command == "relay":
            timeout = args.relay_timeout if hasattr(args, "relay_timeout") else args.timeout or DEFAULT_RELAY_TIMEOUT
            result = relay_stress_test(
                base_url=args.base_url,
                count=args.count,
                timeout=timeout,
                text=args.text if hasattr(args, "text") else "負荷テスト中のメッセージです"
            )
        
        elif args.command == "chaos":
            timeout = args.relay_timeout if hasattr(args, "relay_timeout") else args.timeout or DEFAULT_RELAY_TIMEOUT
            result = chaos_test(
                base_url=args.base_url,
                count=args.count,
                timeout=timeout,
                scenario=args.scenario if hasattr(args, "scenario") else "clarify_mini"
            )
        
    except KeyboardInterrupt:
        log("")
        log("⚠️  テストが中断されました", "WARN")
        return
    except Exception as e:
        log(f"❌ 予期しないエラー: {e}", "ERROR")
        import traceback
        traceback.print_exc()
        return
    
    # 結果を保存
    if result:
        if args.save_format in ("json", "both"):
            save_results(result["test_name"], result, format="json")
        if args.save_format in ("csv", "both"):
            save_results(result["test_name"], result, format="csv")
        
        # サマリー表示
        log("")
        log("=" * 60)
        log("テスト結果サマリー")
        log("=" * 60)
        log(f"テスト名: {result['test_name']}")
        log(f"総テスト数: {result['total']}")
        log(f"成功: {result['success']} ({result['success']/result['total']*100:.1f}%)" if result['total'] > 0 else "成功: 0")
        log(f"失敗: {result['failure']} ({result['failure']/result['total']*100:.1f}%)" if result['total'] > 0 else "失敗: 0")
        
        if result.get("failure_patterns"):
            log("失敗パターン:")
            for pattern, count in result["failure_patterns"].items():
                log(f"  {pattern}: {count}回")
        
        log("=" * 60)
        log("")
        log("テストが完了しました。")


if __name__ == "__main__":
    main()
