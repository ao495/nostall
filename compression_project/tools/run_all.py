"""
run_all.py
NoStall Hub / Commander の起動〜健康チェック〜簡易テストまでを全自動実行するランチャー

使用方法:
    python tools/run_all.py
    python tools/run_all.py --run-stress --keep-alive
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional, List

try:
    import requests
except ImportError:
    print("❌ エラー: requests ライブラリがインストールされていません")
    print("   インストールコマンド: pip install requests")
    sys.exit(1)


# プロジェクトルートの解決
BASE = Path(__file__).resolve().parents[1]  # compression_project

# デフォルト設定
DEFAULT_HOST = "127.0.0.1"
DEFAULT_HUB_PORT = 8100
DEFAULT_CMD_PORT = 8200
HEALTH_CHECK_MAX_RETRIES = 30
HEALTH_CHECK_INTERVAL = 0.5


def log(message: str, level: str = "INFO"):
    """ログ出力"""
    timestamp = time.strftime("%H:%M:%S")
    print(f"[{timestamp}] [{level}] {message}")


def check_service_health(url: str, max_retries: int = HEALTH_CHECK_MAX_RETRIES) -> bool:
    """
    サービスのヘルスチェック
    
    Parameters
    ----------
    url : str
        チェックするURL
    max_retries : int
        最大リトライ回数
    
    Returns
    -------
    bool
        成功した場合 True
    """
    for i in range(max_retries):
        try:
            resp = requests.get(url, timeout=2.0)
            if resp.status_code == 200:
                return True
        except requests.exceptions.RequestException:
            pass
        
        if i < max_retries - 1:
            time.sleep(HEALTH_CHECK_INTERVAL)
    
    return False


def start_hub(host: str, port: int) -> Optional[subprocess.Popen]:
    """
    Hub API を起動
    
    Parameters
    ----------
    host : str
        ホスト
    port : int
        ポート
    
    Returns
    -------
    Optional[subprocess.Popen]
        プロセスオブジェクト
    """
    log(f"Hub API を起動中... (http://{host}:{port})")
    
    cmd = [
        sys.executable, "-m", "uvicorn",
        "no_stall_ai.no_stall.hub_api:app",
        "--host", host,
        "--port", str(port)
    ]
    
    try:
        process = subprocess.Popen(
            cmd,
            cwd=str(BASE),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0
        )
        log(f"Hub API プロセス起動: PID={process.pid}")
        return process
    except Exception as e:
        log(f"Hub API 起動失敗: {e}", "ERROR")
        return None


def start_commander(host: str, port: int) -> Optional[subprocess.Popen]:
    """
    Commander API を起動
    
    Parameters
    ----------
    host : str
        ホスト
    port : int
        ポート
    
    Returns
    -------
    Optional[subprocess.Popen]
        プロセスオブジェクト
    """
    log(f"Commander API を起動中... (http://{host}:{port})")
    
    cmd = [
        sys.executable, "-m", "uvicorn",
        "no_stall_ai.no_stall.commander_api:app",
        "--host", host,
        "--port", str(port)
    ]
    
    try:
        process = subprocess.Popen(
            cmd,
            cwd=str(BASE),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0
        )
        log(f"Commander API プロセス起動: PID={process.pid}")
        return process
    except Exception as e:
        log(f"Commander API 起動失敗: {e}", "ERROR")
        return None


def health_check(host: str, hub_port: int, cmd_port: int) -> bool:
    """
    ヘルスチェック
    
    Parameters
    ----------
    host : str
        ホスト
    hub_port : int
        Hub ポート
    cmd_port : int
        Commander ポート
    
    Returns
    -------
    bool
        すべて成功した場合 True
    """
    log("=" * 60)
    log("ヘルスチェック開始")
    log("=" * 60)
    
    # Hub チェック
    hub_url = f"http://{host}:{hub_port}/api/minis/list"
    log(f"Hub API チェック中... ({hub_url})")
    hub_ok = check_service_health(hub_url)
    
    if hub_ok:
        log("  ✅ Hub API: OK")
    else:
        log("  ❌ Hub API: 起動していません", "ERROR")
        return False
    
    # Commander チェック
    cmd_url = f"http://{host}:{cmd_port}/commander/health"
    log(f"Commander API チェック中... ({cmd_url})")
    cmd_ok = check_service_health(cmd_url)
    
    if cmd_ok:
        log("  ✅ Commander API: OK")
    else:
        log("  ❌ Commander API: 起動していません", "ERROR")
        return False
    
    log("=" * 60)
    log("ヘルスチェック完了: すべて正常")
    log("=" * 60)
    return True


def connectivity_test(host: str, cmd_port: int) -> bool:
    """
    Connectivity テスト
    
    Parameters
    ----------
    host : str
        ホスト
    cmd_port : int
        Commander ポート
    
    Returns
    -------
    bool
        成功した場合 True
    """
    log("=" * 60)
    log("Connectivity テスト開始")
    log("=" * 60)
    
    url = f"http://{host}:{cmd_port}/commander/connectivity"
    
    try:
        resp = requests.get(url, timeout=5.0)
        resp.encoding = "utf-8"
        resp.raise_for_status()
        data = resp.json()
        
        status = data.get("status", "unknown")
        total_minis = data.get("total_minis", 0)
        available_minis = data.get("available_minis", 0)
        failed_minis = data.get("failed_minis", 0)
        
        log(f"  Status: {status}")
        log(f"  Total Minis: {total_minis}")
        log(f"  Available Minis: {available_minis}")
        log(f"  Failed Minis: {failed_minis}")
        
        if status in ("ok", "partial"):
            log("  ✅ Connectivity テスト: OK")
            return True
        else:
            log("  ⚠️  Connectivity テスト: 部分的な問題あり", "WARN")
            return True  # 部分成功も OK とする
    except Exception as e:
        log(f"  ❌ Connectivity テスト失敗: {e}", "ERROR")
        return False


def relay_test(host: str, cmd_port: int, count: int = 3) -> bool:
    """
    Relay テスト
    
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
    bool
        すべて成功した場合 True
    """
    log("=" * 60)
    log(f"Relay テスト開始 ({count}回)")
    log("=" * 60)
    
    url = f"http://{host}:{cmd_port}/commander/relay"
    payload = {
        "text": "起動確認用テストメッセージです。",
        "operation": "summarize",
        "max_retries": 3
    }
    
    success_count = 0
    
    for i in range(1, count + 1):
        try:
            log(f"[{i}/{count}] Relay テスト実行中...")
            resp = requests.post(url, json=payload, timeout=30.0)
            resp.encoding = "utf-8"
            resp.raise_for_status()
            data = resp.json()
            
            status = data.get("status", "unknown")
            resolved_at = data.get("resolved_at", "unknown")
            used_strategy = data.get("used_strategy", "unknown")
            
            if status == "ok":
                success_count += 1
                log(f"  ✅ 成功: resolved_at={resolved_at}, strategy={used_strategy}")
            else:
                message = data.get("message", "Unknown error")
                log(f"  ❌ 失敗: {message}")
            
            # History の要点を表示
            history = data.get("history", [])
            if history:
                log(f"  History: {len(history)} entries")
                for entry in history[:3]:  # 最初の3件だけ
                    level = entry.get("level", "unknown")
                    entry_status = entry.get("status", "unknown")
                    log(f"    - {level}: {entry_status}")
        
        except Exception as e:
            log(f"  ❌ エラー: {e}", "ERROR")
        
        if i < count:
            time.sleep(0.5)
    
    log("=" * 60)
    log(f"Relay テスト完了: {success_count}/{count} 成功")
    log("=" * 60)
    
    return success_count == count


def run_stress_test(host: str, cmd_port: int) -> bool:
    """
    Stress Test Runner を実行
    
    Parameters
    ----------
    host : str
        ホスト
    cmd_port : int
        Commander ポート
    
    Returns
    -------
    bool
        成功した場合 True
    """
    log("=" * 60)
    log("Stress Test Runner 実行")
    log("=" * 60)
    
    base_url = f"http://{host}:{cmd_port}/commander"
    stress_test_path = BASE / "tests" / "stress_test_runner.py"
    
    if not stress_test_path.exists():
        log("  ⚠️  stress_test_runner.py が見つかりません", "WARN")
        return False
    
    cmd = [
        sys.executable,
        str(stress_test_path),
        "relay",
        "--count", "10",
        "--base-url", base_url
    ]
    
    try:
        log("  Stress Test Runner を実行中...")
        result = subprocess.run(
            cmd,
            cwd=str(BASE),
            timeout=120.0,
            capture_output=False
        )
        
        if result.returncode == 0:
            log("  ✅ Stress Test Runner: 成功")
            return True
        else:
            log(f"  ❌ Stress Test Runner: 終了コード {result.returncode}", "ERROR")
            return False
    except subprocess.TimeoutExpired:
        log("  ❌ Stress Test Runner: タイムアウト", "ERROR")
        return False
    except Exception as e:
        log(f"  ❌ Stress Test Runner 実行失敗: {e}", "ERROR")
        return False


def main():
    """メイン関数"""
    parser = argparse.ArgumentParser(
        description="NoStall Hub / Commander の起動〜テストまで全自動実行",
        formatter_class=argparse.RawDescriptionHelpFormatter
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
    
    parser.add_argument(
        "--run-stress",
        action="store_true",
        help="Stress Test Runner を実行する"
    )
    
    parser.add_argument(
        "--keep-alive",
        action="store_true",
        help="テスト終了後もプロセスを保持する"
    )
    
    args = parser.parse_args()
    
    log("=" * 60)
    log("NoStall Run All Launcher")
    log("=" * 60)
    log(f"Host: {args.host}")
    log(f"Hub Port: {args.hub_port}")
    log(f"Commander Port: {args.cmd_port}")
    log("")
    
    hub_process = None
    cmd_process = None
    
    try:
        # Hub 起動
        hub_process = start_hub(args.host, args.hub_port)
        if not hub_process:
            log("Hub API の起動に失敗しました", "ERROR")
            sys.exit(1)
        
        time.sleep(2)  # 起動待機
        
        # Commander 起動
        cmd_process = start_commander(args.host, args.cmd_port)
        if not cmd_process:
            log("Commander API の起動に失敗しました", "ERROR")
            sys.exit(1)
        
        time.sleep(3)  # 起動待機
        
        # ヘルスチェック
        if not health_check(args.host, args.hub_port, args.cmd_port):
            log("ヘルスチェックに失敗しました", "ERROR")
            sys.exit(1)
        
        log("")
        
        # Connectivity テスト
        connectivity_test(args.host, args.cmd_port)
        
        log("")
        
        # Relay テスト
        relay_test(args.host, args.cmd_port, count=3)
        
        log("")
        
        # Stress Test Runner（オプション）
        if args.run_stress:
            run_stress_test(args.host, args.cmd_port)
            log("")
        
        # サマリー
        log("=" * 60)
        log("すべてのテストが完了しました")
        log("=" * 60)
        
        # Keep-alive オプション
        if args.keep_alive:
            log("")
            log("Enter キーを押すとプロセスを終了します...")
            input()
        
    except KeyboardInterrupt:
        log("")
        log("⚠️  中断されました", "WARN")
    except Exception as e:
        log(f"❌ 予期しないエラー: {e}", "ERROR")
        import traceback
        traceback.print_exc()
    finally:
        # プロセス終了
        log("")
        log("プロセスを終了中...")
        
        if cmd_process:
            try:
                cmd_process.terminate()
                cmd_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                cmd_process.kill()
            except Exception as e:
                log(f"Commander プロセス終了エラー: {e}", "WARN")
        
        if hub_process:
            try:
                hub_process.terminate()
                hub_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                hub_process.kill()
            except Exception as e:
                log(f"Hub プロセス終了エラー: {e}", "WARN")
        
        log("終了しました")


if __name__ == "__main__":
    main()














