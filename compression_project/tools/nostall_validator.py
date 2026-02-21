"""
nostall_validator.py
NoStall 全体の状態をチェックし、スコアリング付きの総合診断レポートを出す

使用方法:
    python tools/nostall_validator.py
    python tools/nostall_validator.py --host 127.0.0.1 --cmd-port 8200 --hub-port 8100
"""
import argparse
import sys
import time
from typing import Dict, Any, List, Tuple

try:
    import requests
except ImportError:
    print("❌ エラー: requests ライブラリがインストールされていません")
    print("   インストールコマンド: pip install requests")
    sys.exit(1)


# デフォルト設定
DEFAULT_HOST = "127.0.0.1"
DEFAULT_HUB_PORT = 8100
DEFAULT_CMD_PORT = 8200
RELAY_TEST_COUNT = 3


def check_commander_health(host: str, cmd_port: int) -> Tuple[bool, Dict[str, Any]]:
    """
    Commander Health チェック
    
    Parameters
    ----------
    host : str
        ホスト
    cmd_port : int
        Commander ポート
    
    Returns
    -------
    Tuple[bool, Dict[str, Any]]
        (成功したか, レスポンスデータ)
    """
    url = f"http://{host}:{cmd_port}/commander/health"
    
    try:
        resp = requests.get(url, timeout=5.0)
        resp.encoding = "utf-8"
        resp.raise_for_status()
        data = resp.json()
        
        status = data.get("status", "unknown")
        return status == "ok", data
    except Exception:
        return False, {}


def check_connectivity(host: str, cmd_port: int) -> Tuple[bool, Dict[str, Any]]:
    """
    Connectivity チェック
    
    Parameters
    ----------
    host : str
        ホスト
    cmd_port : int
        Commander ポート
    
    Returns
    -------
    Tuple[bool, Dict[str, Any]]
        (成功したか, レスポンスデータ)
    """
    url = f"http://{host}:{cmd_port}/commander/connectivity"
    
    try:
        resp = requests.get(url, timeout=5.0)
        resp.encoding = "utf-8"
        resp.raise_for_status()
        data = resp.json()
        
        status = data.get("status", "unknown")
        return status in ("ok", "partial"), data
    except Exception:
        return False, {}


def run_relay_tests(host: str, cmd_port: int, count: int = RELAY_TEST_COUNT) -> Dict[str, Any]:
    """
    Relay テストを複数回実行
    
    Parameters
    ----------
    host : str
        ホスト
    cmd_port : int
        Commander ポート
    count : int
        テスト回数
    
    Returns
    -------
    Dict[str, Any]
        テスト結果（success_count, total_count, resolved_at_distribution, latencies）
    """
    url = f"http://{host}:{cmd_port}/commander/relay"
    payload = {
        "text": "バリデーションテストメッセージです。",
        "operation": "summarize",
        "max_retries": 3
    }
    
    success_count = 0
    resolved_at_distribution = {}
    latencies = []
    
    for i in range(count):
        try:
            start_time = time.perf_counter()
            resp = requests.post(url, json=payload, timeout=30.0)
            elapsed = time.perf_counter() - start_time
            
            resp.encoding = "utf-8"
            resp.raise_for_status()
            data = resp.json()
            
            status = data.get("status", "unknown")
            resolved_at = data.get("resolved_at", "unknown")
            
            if status == "ok":
                success_count += 1
                resolved_at_distribution[resolved_at] = resolved_at_distribution.get(resolved_at, 0) + 1
            
            latencies.append(elapsed)
        
        except Exception:
            latencies.append(30.0)  # タイムアウトとして記録
    
    return {
        "success_count": success_count,
        "total_count": count,
        "resolved_at_distribution": resolved_at_distribution,
        "latencies": latencies
    }


def calculate_score(
    commander_health_ok: bool,
    connectivity_ok: bool,
    connectivity_data: Dict[str, Any],
    relay_results: Dict[str, Any]
) -> Tuple[int, List[str]]:
    """
    スコアを計算
    
    Parameters
    ----------
    commander_health_ok : bool
        Commander Health が OK か
    connectivity_ok : bool
        Connectivity が OK か
    connectivity_data : Dict[str, Any]
        Connectivity データ
    relay_results : Dict[str, Any]
        Relay テスト結果
    
    Returns
    -------
    Tuple[int, List[str]]
        (スコア, メッセージリスト)
    """
    score = 100
    messages = []
    
    # Commander Health チェック
    if not commander_health_ok:
        score -= 50
        messages.append("Commander health 失敗 → -50")
    else:
        messages.append("[OK] Commander health")
    
    # Connectivity チェック
    if not connectivity_ok:
        score -= 30
        messages.append("Connectivity 失敗 → -30")
    else:
        failed_minis = connectivity_data.get("failed_minis", 0)
        total_minis = connectivity_data.get("total_minis", 0)
        available_minis = connectivity_data.get("available_minis", 0)
        
        if failed_minis > 0:
            score -= 10
            messages.append(f"failed_minis > 0 ({failed_minis}) → -10")
        
        messages.append(f"[OK] Connectivity ({available_minis}/{total_minis} minis, {failed_minis} failed)")
    
    # Relay テスト
    success_count = relay_results.get("success_count", 0)
    total_count = relay_results.get("total_count", 0)
    success_rate = success_count / total_count if total_count > 0 else 0.0
    
    if success_rate < 1.0:
        score -= 20
        messages.append(f"Relay 成功率 < 100% ({success_count}/{total_count}) → -20")
    else:
        messages.append(f"[OK] Relay ({success_count}/{total_count} succeeded)")
    
    # レイテンシチェック
    latencies = relay_results.get("latencies", [])
    if latencies:
        avg_latency = sum(latencies) / len(latencies)
        max_latency = max(latencies)
        
        messages.append(f"avg {avg_latency:.2f}s, max {max_latency:.2f}s")
        
        if avg_latency > 2.0:
            score -= 10
            messages.append(f"レイテンシ平均が 2秒超え ({avg_latency:.2f}s) → -10")
    
    return max(0, score), messages


def print_report(
    commander_health_ok: bool,
    connectivity_ok: bool,
    connectivity_data: Dict[str, Any],
    relay_results: Dict[str, Any],
    score: int,
    messages: List[str]
):
    """
    レポートを表示
    
    Parameters
    ----------
    commander_health_ok : bool
        Commander Health が OK か
    connectivity_ok : bool
        Connectivity が OK か
    connectivity_data : Dict[str, Any]
        Connectivity データ
    relay_results : Dict[str, Any]
        Relay テスト結果
    score : int
        スコア
    messages : List[str]
        メッセージリスト
    """
    print("=" * 60)
    print("=== NoStall Auto Validation ===")
    print("=" * 60)
    print()
    
    # Commander Health
    if commander_health_ok:
        print("[OK] Commander health")
    else:
        print("[NG] Commander health")
    
    # Connectivity
    if connectivity_ok:
        failed_minis = connectivity_data.get("failed_minis", 0)
        total_minis = connectivity_data.get("total_minis", 0)
        available_minis = connectivity_data.get("available_minis", 0)
        print(f"[OK] Connectivity ({available_minis}/{total_minis} minis, {failed_minis} failed)")
    else:
        print("[NG] Connectivity")
    
    # Relay
    success_count = relay_results.get("success_count", 0)
    total_count = relay_results.get("total_count", 0)
    resolved_at_distribution = relay_results.get("resolved_at_distribution", {})
    latencies = relay_results.get("latencies", [])
    
    if success_count == total_count:
        print(f"[OK] Relay ({success_count}/{total_count} succeeded", end="")
        if latencies:
            avg_latency = sum(latencies) / len(latencies)
            print(f", avg {avg_latency:.2f}s", end="")
        print(")")
    else:
        print(f"[NG] Relay ({success_count}/{total_count} succeeded)")
    
    # 解決レベル分布
    if resolved_at_distribution:
        print("  解決レベル分布:")
        for level, count in resolved_at_distribution.items():
            print(f"    {level}: {count}回")
    
    print("-" * 60)
    
    # スコア
    score_emoji = "✅ Stable" if score >= 80 else "⚠️  Warning" if score >= 60 else "❌ Critical"
    print(f"TOTAL SCORE: {score} / 100  {score_emoji}")
    
    print("=" * 60)


def main():
    """メイン関数"""
    parser = argparse.ArgumentParser(
        description="NoStall 全体の状態をチェックし、スコアリング付きの総合診断レポートを出す"
    )
    
    parser.add_argument(
        "--host",
        type=str,
        default=DEFAULT_HOST,
        help=f"ホスト（デフォルト: {DEFAULT_HOST}）"
    )
    
    parser.add_argument(
        "--hub-port",
        type=int,
        default=DEFAULT_HUB_PORT,
        help=f"Hub ポート（デフォルト: {DEFAULT_HUB_PORT}）"
    )
    
    parser.add_argument(
        "--cmd-port",
        type=int,
        default=DEFAULT_CMD_PORT,
        help=f"Commander ポート（デフォルト: {DEFAULT_CMD_PORT}）"
    )
    
    args = parser.parse_args()
    
    # Commander Health チェック
    commander_health_ok, commander_data = check_commander_health(args.host, args.cmd_port)
    
    if not commander_health_ok:
        print("❌ エラー: Commander API が起動していません")
        print(f"   URL: http://{args.host}:{args.cmd_port}/commander/health")
        sys.exit(1)
    
    # Connectivity チェック
    connectivity_ok, connectivity_data = check_connectivity(args.host, args.cmd_port)
    
    if not connectivity_ok:
        print("⚠️  警告: Connectivity チェックに失敗しました")
        print("   続行しますが、結果に影響があります...")
    
    # Relay テスト
    print("Relay テストを実行中...")
    relay_results = run_relay_tests(args.host, args.cmd_port, count=RELAY_TEST_COUNT)
    
    # スコア計算
    score, messages = calculate_score(
        commander_health_ok,
        connectivity_ok,
        connectivity_data,
        relay_results
    )
    
    # レポート表示
    print_report(
        commander_health_ok,
        connectivity_ok,
        connectivity_data,
        relay_results,
        score,
        messages
    )
    
    # 終了コード
    sys.exit(0 if score >= 80 else 1)


if __name__ == "__main__":
    main()














