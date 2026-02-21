"""
nostall_dashboard_cli.py
NoStall Commander 開発者向け CLI ダッシュボード

使用方法:
    python tools/nostall_dashboard_cli.py
    python tools/nostall_dashboard_cli.py --base-url http://127.0.0.1:8200
"""
import argparse
import json
import os
import requests
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List
from urllib.parse import urlparse


# デフォルト設定
DEFAULT_BASE_URL = "http://127.0.0.1:8200/commander"
DEFAULT_TIMEOUT = 5.0

# プロジェクトルートのパス
PROJECT_ROOT = Path(__file__).parent.parent
LOG_DIR = PROJECT_ROOT / "logs"
REPORTS_DIR = PROJECT_ROOT / "no_stall_ai" / "no_stall" / "reports"


def clear_screen():
    """画面をクリア（Windows対応）"""
    os.system("cls" if os.name == "nt" else "clear")


def print_header(title: str):
    """ヘッダーを表示"""
    print("=" * 70)
    print(f"  {title}")
    print("=" * 70)
    print()


def print_table(headers: List[str], rows: List[List[str]], max_width: int = 70):
    """
    表形式でデータを表示
    
    Parameters
    ----------
    headers : List[str]
        ヘッダー行
    rows : List[List[str]]
        データ行のリスト
    max_width : int
        最大幅
    """
    if not rows:
        print("  （データなし）")
        return
    
    # 列幅を計算
    col_widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            if i < len(col_widths):
                col_widths[i] = max(col_widths[i], len(str(cell)))
    
    # ヘッダーを表示
    header_line = " | ".join(h.ljust(col_widths[i]) for i, h in enumerate(headers))
    print(f"  {header_line}")
    print(f"  {'-' * len(header_line)}")
    
    # データ行を表示
    for row in rows:
        data_line = " | ".join(str(cell).ljust(col_widths[i]) for i, cell in enumerate(row))
        print(f"  {data_line}")


def get_health(base_url: str) -> Optional[Dict[str, Any]]:
    """
    Health Check を実行
    
    Parameters
    ----------
    base_url : str
        ベースURL
    
    Returns
    -------
    Optional[Dict[str, Any]]
        Health Check 結果
    """
    try:
        resp = requests.get(f"{base_url}/health", timeout=DEFAULT_TIMEOUT)
        resp.encoding = "utf-8"
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"  ❌ エラー: {e}")
        return None


def get_connectivity(base_url: str) -> Optional[Dict[str, Any]]:
    """
    Connectivity Check を実行
    
    Parameters
    ----------
    base_url : str
        ベースURL
    
    Returns
    -------
    Optional[Dict[str, Any]]
        Connectivity Check 結果
    """
    try:
        resp = requests.get(f"{base_url}/connectivity", timeout=DEFAULT_TIMEOUT)
        resp.encoding = "utf-8"
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"  ❌ エラー: {e}")
        return None


def run_relay_test(base_url: str, text: str = "テストメッセージです") -> Optional[Dict[str, Any]]:
    """
    単発 Relay テストを実行
    
    Parameters
    ----------
    base_url : str
        ベースURL
    text : str
        テスト用テキスト
    
    Returns
    -------
    Optional[Dict[str, Any]]
        Relay テスト結果
    """
    try:
        payload = {
            "text": text,
            "operation": "summarize",
            "max_retries": 3
        }
        resp = requests.post(f"{base_url}/relay", json=payload, timeout=30.0)
        resp.encoding = "utf-8"
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"  ❌ エラー: {e}")
        return None


def list_log_files(directory: Path, pattern: str = "*", limit: int = 10) -> List[Path]:
    """
    ログファイルの一覧を取得
    
    Parameters
    ----------
    directory : Path
        ディレクトリパス
    pattern : str
        ファイルパターン
    limit : int
        最大件数
    
    Returns
    -------
    List[Path]
        ログファイルのパスのリスト
    """
    if not directory.exists():
        return []
    
    files = sorted(
        directory.glob(pattern),
        key=lambda p: p.stat().st_mtime if p.exists() else 0,
        reverse=True
    )
    return files[:limit]


def menu_health_connectivity(base_url: str):
    """Health / Connectivity の取得"""
    clear_screen()
    print_header("Health / Connectivity Check")
    
    print("Health Check を実行中...")
    health = get_health(base_url)
    
    if health:
        print("\n【Health Check 結果】")
        print(f"  Status: {health.get('status', 'unknown')}")
        print(f"  Commander: {health.get('commander', 'unknown')}")
        
        connectivity = health.get("connectivity", {})
        if connectivity:
            print(f"  Connectivity Status: {connectivity.get('status', 'unknown')}")
            print(f"  Total Minis: {connectivity.get('total_minis', 0)}")
            print(f"  Available Minis: {connectivity.get('available_minis', 0)}")
            print(f"  Failed Minis: {connectivity.get('failed_minis', 0)}")
    
    print("\nConnectivity Check を実行中...")
    connectivity = get_connectivity(base_url)
    
    if connectivity:
        print("\n【Connectivity Check 結果】")
        print(f"  Status: {connectivity.get('status', 'unknown')}")
        print(f"  Total Minis: {connectivity.get('total_minis', 0)}")
        print(f"  Available Minis: {connectivity.get('available_minis', 0)}")
        print(f"  Failed Minis: {connectivity.get('failed_minis', 0)}")
        
        # Mini タイプ別の統計
        clarify_minis = connectivity.get('clarify_minis', 0)
        commit_minis = connectivity.get('commit_minis', 0)
        judge_minis = connectivity.get('judge_minis', 0)
        other_minis = connectivity.get('other_minis', 0)
        
        print("\n【Mini タイプ別統計】")
        print(f"  Clarify Minis: {clarify_minis}")
        print(f"  Commit Minis: {commit_minis}")
        print(f"  Judge Minis: {judge_minis}")
        print(f"  Other Minis: {other_minis}")
        
        # Mini 詳細
        mini_details = connectivity.get('mini_details', [])
        if mini_details:
            print("\n【Mini 詳細】")
            headers = ["Mini ID", "Status", "OK Count", "Total Count"]
            rows = []
            for detail in mini_details[:10]:  # 最大10件表示
                mini_id = detail.get('mini_id', 'unknown')
                status = detail.get('status', 'unknown')
                ok_count = detail.get('ok_count', 0)
                total_count = detail.get('total_count', 0)
                rows.append([mini_id[:20], status, str(ok_count), str(total_count)])
            print_table(headers, rows)
    
    print("\n" + "=" * 70)
    input("\nEnter キーを押してメニューに戻る...")


def menu_relay_test(base_url: str):
    """単発 Relay テスト"""
    clear_screen()
    print_header("単発 Relay テスト")
    
    print("テスト用テキストを入力してください（Enter でデフォルトを使用）:")
    text = input(">>> ").strip()
    if not text:
        text = "テストメッセージです"
    
    print(f"\nRelay テストを実行中... (text: {text[:50]}...)")
    result = run_relay_test(base_url, text)
    
    if result:
        print("\n【Relay テスト結果】")
        print(f"  Status: {result.get('status', 'unknown')}")
        print(f"  Resolved At: {result.get('resolved_at', 'unknown')}")
        print(f"  Used Strategy: {result.get('used_strategy', 'unknown')}")
        
        selected_mini_ids = result.get('selected_mini_ids', [])
        if selected_mini_ids:
            print(f"  Selected Mini IDs: {', '.join(selected_mini_ids)}")
        
        # History
        history = result.get('history', [])
        if history:
            print("\n【History】")
            headers = ["Level", "Status", "Error"]
            rows = []
            for entry in history:
                level = entry.get('level', 'unknown')
                status = entry.get('status', 'unknown')
                error = entry.get('error', '')
                rows.append([level, status, error[:30] if error else ''])
            print_table(headers, rows)
        
        # Recovery 情報
        if result.get('status') == 'error':
            suggestion = result.get('suggestion', '')
            recovery_action = result.get('recovery_action', '')
            if suggestion:
                print(f"\n【Recovery Suggestion】")
                print(f"  {suggestion}")
            if recovery_action:
                print(f"  Recommended Action: {recovery_action}")
    
    print("\n" + "=" * 70)
    input("\nEnter キーを押してメニューに戻る...")


def menu_stress_test(base_url: str):
    """簡易 Stress Test"""
    clear_screen()
    print_header("簡易 Stress Test")
    
    print("テスト回数を入力してください（デフォルト: 5）:")
    count_input = input(">>> ").strip()
    count = int(count_input) if count_input.isdigit() else 5
    
    print(f"\n{count}回の Relay テストを実行します...")
    
    success_count = 0
    failure_count = 0
    results = []
    
    for i in range(1, count + 1):
        print(f"\n[{i}/{count}] 実行中...", end="", flush=True)
        result = run_relay_test(base_url, f"ストレステスト {i}")
        
        if result:
            status = result.get('status', 'unknown')
            if status == 'ok':
                success_count += 1
                print(" ✅")
            else:
                failure_count += 1
                print(f" ❌ ({result.get('message', 'error')})")
            
            results.append({
                "iteration": i,
                "status": status,
                "resolved_at": result.get('resolved_at', 'unknown')
            })
        else:
            failure_count += 1
            print(" ❌")
            results.append({
                "iteration": i,
                "status": "error",
                "resolved_at": "unknown"
            })
    
    print("\n【Stress Test 結果】")
    print(f"  総テスト数: {count}")
    print(f"  成功: {success_count} ({success_count/count*100:.1f}%)" if count > 0 else "  成功: 0")
    print(f"  失敗: {failure_count} ({failure_count/count*100:.1f}%)" if count > 0 else "  失敗: 0")
    
    # 解決レベル分布
    resolved_at_counts = {}
    for r in results:
        resolved_at = r.get('resolved_at', 'unknown')
        resolved_at_counts[resolved_at] = resolved_at_counts.get(resolved_at, 0) + 1
    
    if resolved_at_counts:
        print("\n【解決レベル分布】")
        for level, count in resolved_at_counts.items():
            print(f"  {level}: {count}回")
    
    print("\n" + "=" * 70)
    input("\nEnter キーを押してメニューに戻る...")


def menu_log_files():
    """ログファイルの一覧表示"""
    clear_screen()
    print_header("ログファイル一覧")
    
    # logs/ ディレクトリ
    print("【logs/ ディレクトリ】")
    log_files = list_log_files(LOG_DIR, "*.csv", limit=10)
    if log_files:
        headers = ["ファイル名", "サイズ", "更新日時"]
        rows = []
        for f in log_files:
            size = f.stat().st_size if f.exists() else 0
            mtime = datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S") if f.exists() else "unknown"
            rows.append([f.name, f"{size:,} bytes", mtime])
        print_table(headers, rows)
    else:
        print("  （ファイルなし）")
    
    # reports/ ディレクトリ
    print("\n【reports/ ディレクトリ】")
    report_files = list_log_files(REPORTS_DIR, "*.jsonl", limit=10)
    if report_files:
        headers = ["ファイル名", "サイズ", "更新日時"]
        rows = []
        for f in report_files:
            size = f.stat().st_size if f.exists() else 0
            mtime = datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S") if f.exists() else "unknown"
            rows.append([f.name, f"{size:,} bytes", mtime])
        print_table(headers, rows)
    else:
        print("  （ファイルなし）")
    
    print("\n" + "=" * 70)
    input("\nEnter キーを押してメニューに戻る...")


def menu_auto_validator(base_url: str):
    """Auto Validator を実行"""
    clear_screen()
    print_header("Auto Validator 実行")
    
    print("Auto Validator を実行中...")
    print()
    
    import subprocess
    import sys
    
    # base_url から host と port を抽出
    # http://127.0.0.1:8200/commander -> host=127.0.0.1, cmd_port=8200
    try:
        parsed = urlparse(base_url)
        host = parsed.hostname or "127.0.0.1"
        cmd_port = parsed.port or 8200
        hub_port = 8100  # デフォルト
    except Exception:
        host = "127.0.0.1"
        cmd_port = 8200
        hub_port = 8100
    
    validator_path = PROJECT_ROOT / "tools" / "nostall_validator.py"
    
    if not validator_path.exists():
        print("  ❌ nostall_validator.py が見つかりません")
        print("\n" + "=" * 70)
        input("\nEnter キーを押してメニューに戻る...")
        return
    
    cmd = [
        sys.executable,
        str(validator_path),
        "--host", host,
        "--cmd-port", str(cmd_port),
        "--hub-port", str(hub_port)
    ]
    
    try:
        result = subprocess.run(
            cmd,
            cwd=str(PROJECT_ROOT),
            timeout=60.0
        )
        
        if result.returncode == 0:
            print("\n  ✅ Auto Validator: 成功")
        else:
            print(f"\n  ⚠️  Auto Validator: 終了コード {result.returncode}")
    except subprocess.TimeoutExpired:
        print("\n  ❌ Auto Validator: タイムアウト")
    except Exception as e:
        print(f"\n  ❌ Auto Validator 実行失敗: {e}")
    
    print("\n" + "=" * 70)
    input("\nEnter キーを押してメニューに戻る...")


def menu_log_analyzer():
    """Log Analyzer を実行"""
    clear_screen()
    print_header("Log Analyzer 実行")
    
    print("Log Analyzer を実行中...")
    print()
    
    import subprocess
    import sys
    
    analyzer_path = PROJECT_ROOT / "tools" / "nostall_log_analyzer.py"
    
    if not analyzer_path.exists():
        print("  ❌ nostall_log_analyzer.py が見つかりません")
        print("\n" + "=" * 70)
        input("\nEnter キーを押してメニューに戻る...")
        return
    
    cmd = [
        sys.executable,
        str(analyzer_path)
    ]
    
    try:
        result = subprocess.run(
            cmd,
            cwd=str(PROJECT_ROOT),
            timeout=30.0
        )
        
        if result.returncode == 0:
            print("\n  ✅ Log Analyzer: 成功")
        else:
            print(f"\n  ⚠️  Log Analyzer: 終了コード {result.returncode}")
    except subprocess.TimeoutExpired:
        print("\n  ❌ Log Analyzer: タイムアウト")
    except Exception as e:
        print(f"\n  ❌ Log Analyzer 実行失敗: {e}")
    
    print("\n" + "=" * 70)
    input("\nEnter キーを押してメニューに戻る...")


def main_menu(base_url: str):
    """メインメニュー"""
    while True:
        clear_screen()
        print_header("NoStall Commander CLI ダッシュボード")
        
        print("ベースURL:", base_url)
        print()
        print("メニュー:")
        print("  1: Health / Connectivity の取得")
        print("  2: 単発 Relay テスト（テキスト入力 → 結果表示）")
        print("  3: 簡易 Stress Test（少数回で OK）")
        print("  4: 直近ログファイルの一覧表示")
        print("  5: Auto Validator を実行")
        print("  6: Log Analyzer を実行")
        print("  0: 終了")
        print()
        
        choice = input("選択してください (0-6): ").strip()
        
        if choice == "1":
            menu_health_connectivity(base_url)
        elif choice == "2":
            menu_relay_test(base_url)
        elif choice == "3":
            menu_stress_test(base_url)
        elif choice == "4":
            menu_log_files()
        elif choice == "5":
            menu_auto_validator(base_url)
        elif choice == "6":
            menu_log_analyzer()
        elif choice == "0":
            print("\n終了します。")
            break
        else:
            print("\n無効な選択です。")
            input("Enter キーを押して続行...")


def main():
    """メイン関数"""
    parser = argparse.ArgumentParser(
        description="NoStall Commander 開発者向け CLI ダッシュボード"
    )
    parser.add_argument(
        "--base-url",
        type=str,
        default=DEFAULT_BASE_URL,
        help=f"Commander API のベースURL（デフォルト: {DEFAULT_BASE_URL}）"
    )
    
    args = parser.parse_args()
    
    try:
        main_menu(args.base_url)
    except KeyboardInterrupt:
        print("\n\n終了します。")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ エラー: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

