"""
nostall_daemon.py

NoStall Daemon - Miniステータス監視デーモン
mini_status.json を監視し、更新が止まった場合やエラー状態を検出したら
Slack通知とFlux Pro再起動を行う
"""

import json
import os
import shutil
import time
import threading
import subprocess
import sys
import requests
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict, Union, Tuple

# schedule ライブラリのインポート（オプション）
try:
    import schedule
    HAS_SCHEDULE = True
except ImportError:
    HAS_SCHEDULE = False
    print("[Scheduler] ⚠️ schedule ライブラリが見つかりません。pip install schedule でインストールしてください。")

# --- 設定ファイル読み込み ---
CONFIG_PATH = Path(__file__).parent / "daemon_config.json"

# デフォルト設定
CHECK_INTERVAL = 10
TIMEOUT_MINUTES = 5
ENABLE_SLACK = True
ENABLE_RESTART = True
MAX_LOG_LINES = 1000
METRICS_REPORT_INTERVAL_MINUTES = 60
DAILY_SUMMARY_TIME = "09:00"

# 設定ファイルを読み込む
try:
    if CONFIG_PATH.exists():
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        CHECK_INTERVAL = config.get("check_interval_sec", 10)
        TIMEOUT_MINUTES = config.get("timeout_minutes", 5)
        ENABLE_SLACK = config.get("enable_slack", True)
        ENABLE_RESTART = config.get("enable_restart", True)
        MAX_LOG_LINES = config.get("max_log_lines", 1000)
        METRICS_REPORT_INTERVAL_MINUTES = config.get("metrics_report_interval_minutes", 60)
        DAILY_SUMMARY_TIME = config.get("daily_summary_time", "09:00")
        print(
            f"[Daemon Config] ✅ 設定読み込み完了: "
            f"interval={CHECK_INTERVAL}s, timeout={TIMEOUT_MINUTES}min, "
            f"slack={ENABLE_SLACK}, restart={ENABLE_RESTART}, "
            f"max_log_lines={MAX_LOG_LINES}, metrics_report={METRICS_REPORT_INTERVAL_MINUTES}min, "
            f"daily_summary={DAILY_SUMMARY_TIME}"
        )
    else:
        print(f"[Daemon Config] ⚠️ 設定ファイルが見つかりません: {CONFIG_PATH}")
        print("[Daemon Config] デフォルト設定を使用します。")
except Exception as e:
    print(f"[Daemon Config] ⚠️ 設定読み込み失敗: {e}")
    print("[Daemon Config] デフォルト設定を使用します。")

# ログファイルパス
LOG_PATH = Path(__file__).parent / "daemon_logs" / "daemon_watch.txt"

# メトリクスファイルパス
METRICS_PATH = Path(__file__).parent / "daemon_logs" / "daemon_metrics.json"

# バックアップディレクトリ
BACKUP_DIR = Path(__file__).parent / "daemon_logs" / "metrics_archive"

# ロックファイルパス
LOCK_FILE = Path(__file__).parent / "daemon_logs" / "daemon.lock"

# スケジュールログパス
SCHEDULER_LOG_PATH = Path(__file__).parent / "daemon_logs" / "scheduler.log"

# エラーログパス
ERROR_LOG_PATH = Path(__file__).parent / "daemon_logs" / "errors.log"

# メトリクスデフォルト値
METRICS_DEFAULT = {
    "total_checks": 0,
    "anomalies_detected": 0,
    "auto_restarts": 0,
    "last_restart": None,
    "uptime_minutes": 0,
    "last_status": None,
    "last_updated": None,
    "daemon_start_time": None,
    "mini_status": "unavailable",
    "mini_last_seen": "-",
    "mini_uptime": 0,
    "mini_stale_notified": False
}


def read_status(path: Path) -> Optional[Dict]:
    """
    ステータスファイルを読み込む

    Args:
        path: ステータスファイルのパス

    Returns:
        ステータスデータの辞書（読み込み失敗時はNone）
    """
    if not path.exists():
        return None

    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError:
        # JSON解析エラーは後でログに記録される
        return None
    except Exception:
        # ファイル読み込みエラーは後でログに記録される
        return None


def read_mini_status(
    path: Optional[Path] = None
) -> Dict[str, Union[str, int]]:
    """
    Miniステータスを読み取る
    
    Args:
        path: Miniステータスファイルのパス（Noneの場合はデフォルトパス）
    
    Returns:
        Miniステータス情報の辞書
    """
    if path is None:
        path = Path(__file__).parent / "mini_logs" / "mini_status.json"
    
    try:
        if not path.exists():
            return {
                "mini_status": "unavailable",
                "mini_last_seen": "-",
                "mini_uptime": 0
            }
        
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return {
                "mini_status": data.get("status", "unknown"),
                "mini_last_seen": data.get("last_heartbeat", data.get("timestamp", "-")),
                "mini_uptime": data.get("uptime_seconds", 0)
            }
    except json.JSONDecodeError as e:
        log_error("MiniステータスJSON解析エラー", e)
        return {
            "mini_status": "unavailable",
            "mini_last_seen": "-",
            "mini_uptime": 0
        }
    except Exception as e:
        log_error("Miniステータス読み込みエラー", e)
        return {
            "mini_status": "unavailable",
            "mini_last_seen": "-",
            "mini_uptime": 0
        }


def check_mini_health() -> bool:
    """
    Mini心拍の異常を検知（10分以上応答がない場合に警告）
    
    Returns:
        正常な場合True、異常な場合False
    """
    try:
        mini_status_data = read_mini_status()
        mini_last_seen = mini_status_data.get("mini_last_seen", "-")
        
        if mini_last_seen == "-" or mini_last_seen is None:
            # ステータスファイルが存在しない、または last_seen が取得できない
            return True  # エラーとして扱わない（まだ起動していない可能性）
        
        try:
            # ISO形式のタイムスタンプを解析
            last_heartbeat = datetime.fromisoformat(mini_last_seen.replace("Z", "+00:00"))
            if last_heartbeat.tzinfo:
                last_heartbeat = last_heartbeat.replace(tzinfo=None)
            
            # 現在時刻との差分を計算
            now = datetime.now()
            time_diff = now - last_heartbeat
            time_diff_minutes = time_diff.total_seconds() / 60
            
            # 10分以上応答がない場合
            if time_diff_minutes >= 10:
                # メトリクスを更新
                metrics = load_metrics()
                was_stale = metrics.get("mini_status") == "stale"
                metrics["mini_status"] = "stale"
                
                # ログに記録
                log_event(f"[Mini Health] ⚠️ Mini応答停止検出: 最終応答から {time_diff_minutes:.1f} 分経過")
                
                # Slack通知（設定で有効な場合のみ、stale状態になった最初の1回だけ）
                if ENABLE_SLACK and not was_stale:
                    try:
                        webhook_url = os.getenv("SLACK_WEBHOOK_URL")
                        if webhook_url:
                            text = (
                                f"⚠️ *Mini応答停止*\n"
                                f"> 最終応答: `{mini_last_seen}`\n"
                                f"> 経過時間: `{time_diff_minutes:.1f} 分`\n"
                                f"> ステータス: `stale`\n"
                                f"_Miniの心拍が {time_diff_minutes:.1f} 分以上更新されていません。_"
                            )
                            payload = {
                                "text": text
                            }
                            response = requests.post(
                                webhook_url,
                                data=json.dumps(payload),
                                headers={'Content-Type': 'application/json'},
                                timeout=10
                            )
                            if response.status_code == 200:
                                log_event("[Mini Health] ✅ Slack通知を送信しました")
                                metrics["mini_stale_notified"] = True
                            else:
                                log_error(f"Slack通知失敗: {response.status_code}")
                    except Exception as e:
                        log_error("Mini応答停止Slack通知エラー", e)
                
                save_metrics(metrics)
                return False
            else:
                # 正常な場合、ステータスを更新
                metrics = load_metrics()
                if metrics.get("mini_status") == "stale":
                    # stale状態から復帰した場合
                    metrics["mini_status"] = mini_status_data.get("mini_status", "active")
                    metrics["mini_stale_notified"] = False  # 通知フラグをリセット
                    save_metrics(metrics)
                    log_event(f"[Mini Health] ✅ Mini応答復帰: 最終応答から {time_diff_minutes:.1f} 分")
                
                return True
                
        except ValueError as e:
            # タイムスタンプの解析エラー
            log_error(f"Mini心拍タイムスタンプ解析エラー: {mini_last_seen}", e)
            return True  # エラーとして扱わない
            
    except Exception as e:
        log_error("Mini心拍異常検知エラー", e)
        return True  # エラーとして扱わない


def notify_slack_daemon(title: str, status: str, elapsed: str, source: str, action: str) -> None:
    """
    Slackへリッチ通知を送信（Daemon専用）
    
    Args:
        title: 通知タイトル
        status: ステータス（例: "cycle_complete", "cycle_stalled"）
        elapsed: 経過時間（文字列形式）
        source: ソース（例: "Flux Pro"）
        action: 対応アクション（例: "再起動実施", "監視継続"）
    """
    try:
        webhook_url = os.getenv("SLACK_WEBHOOK_URL")
        if not webhook_url:
            print("[Slack] Webhook URL 未設定。通知スキップ。")
            return

        payload = {
            "text": (
                f"*⚠️ NoStall Daemon 異常検出*\n"
                f"> *状態:* `{status}`\n"
                f"> *経過:* `{elapsed}`\n"
                f"> *ソース:* `{source}`\n"
                f"> *対応:* {action}\n"
                f"> _{title}_"
            )
        }

        response = requests.post(
            webhook_url,
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
            timeout=10
        )

        if response.status_code == 200:
            print("✅ Slack通知を送信しました。")
        else:
            log_error(f"Slack通知失敗: {response.status_code} {response.text}")
            print(f"[Slack] 通知失敗: {response.status_code} {response.text}")

    except Exception as e:
        log_error("Slack通知エラー", e)
        print(f"[Slack Error] {e}")


def send_metrics_to_slack(metrics: Dict, title: str = "🧭 NoStall Daemon メトリクス報告") -> None:
    """
    SlackにメトリクスをMarkdown形式で送信
    
    Args:
        metrics: メトリクスの辞書
        title: 通知タイトル（デフォルト: "🧭 NoStall Daemon メトリクス報告"）
    """
    try:
        webhook_url = os.getenv("SLACK_WEBHOOK_URL")
        if not webhook_url:
            print("[Slack] Webhook未設定のため通知をスキップします。")
            return

        uptime_minutes = metrics.get("uptime_minutes", 0)
        uptime_hours = uptime_minutes / 60
        uptime_display = f"{uptime_minutes:.1f} 分"
        if uptime_hours >= 1:
            uptime_display = f"{uptime_hours:.1f} 時間 ({uptime_minutes:.1f} 分)"
        
        # Miniステータス情報
        mini_status = metrics.get("mini_status", "unavailable")
        mini_last_seen = metrics.get("mini_last_seen", "-")
        mini_uptime = metrics.get("mini_uptime", 0)
        mini_uptime_minutes = mini_uptime / 60
        mini_uptime_display = f"{mini_uptime} 秒"
        if mini_uptime_minutes >= 1:
            mini_uptime_display = f"{mini_uptime_minutes:.1f} 分 ({mini_uptime} 秒)"

        msg = (
            f"*{title}*\n"
            f"> *Mini 状態:* `{mini_status}`\n"
            f"> *Mini 最終応答:* `{mini_last_seen}`\n"
            f"> *Mini 稼働時間:* `{mini_uptime_display}`\n"
            f"> *監視回数:* `{metrics.get('total_checks', 0)}`\n"
            f"> *異常検出:* `{metrics.get('anomalies_detected', 0)}`\n"
            f"> *再起動回数:* `{metrics.get('auto_restarts', 0)}`\n"
            f"> *Daemon 稼働時間:* `{uptime_display}`\n"
            f"> *最終ステータス:* `{metrics.get('last_status', '-')}`\n"
            f"> *最終更新:* `{metrics.get('last_updated', '-')}`"
        )

        payload = {
            "text": msg
        }

        response = requests.post(
            webhook_url,
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
            timeout=10
        )

        if response.status_code == 200:
            print("[Slack] ✅ メトリクス報告を送信しました。")
        else:
            log_error(f"メトリクス報告通知失敗: {response.status_code}")
            print(f"[Slack] ⚠️ 通知失敗: {response.status_code}")

    except Exception as e:
        log_error("メトリクス報告送信エラー", e)
        print(f"[Slack] 送信エラー: {e}")


def load_metrics() -> Dict:
    """
    メトリクスを読み込む
    
    Returns:
        メトリクスの辞書
    """
    if METRICS_PATH.exists():
        try:
            return json.loads(METRICS_PATH.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"[Daemon Metrics] メトリクス読み込みエラー: {e}")
            return METRICS_DEFAULT.copy()
    
    # ファイルが存在しない場合は初期ファイルを生成
    try:
        METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
        initial_metrics = {
            "status": "ok",
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "uptime": 0
        }
        METRICS_PATH.write_text(
            json.dumps(initial_metrics, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
        print(f"[Daemon Metrics] 初期ファイルを生成しました: {METRICS_PATH}")
        return initial_metrics
    except Exception as e:
        print(f"[Daemon Metrics] 初期ファイル生成エラー: {e}")
        return METRICS_DEFAULT.copy()


def save_metrics(metrics: Dict) -> None:
    """
    メトリクスを保存する
    
    Args:
        metrics: メトリクスの辞書
    """
    try:
        metrics["last_updated"] = datetime.now().isoformat(timespec="seconds")
        METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
        METRICS_PATH.write_text(
            json.dumps(metrics, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
    except Exception as e:
        print(f"[Daemon Metrics] メトリクス保存エラー: {e}")


def update_metrics(event_type: str, status: Optional[str] = None) -> None:
    """
    メトリクス更新（監視・異常・再起動イベント時）
    
    Args:
        event_type: イベントタイプ（"check", "anomaly", "restart"）
        status: ステータス（オプション）
    """
    try:
        metrics = load_metrics()
        
        # イベントタイプに応じてメトリクスを更新
        if event_type == "check":
            metrics["total_checks"] = metrics.get("total_checks", 0) + 1
        elif event_type == "anomaly":
            metrics["total_checks"] = metrics.get("total_checks", 0) + 1
            metrics["anomalies_detected"] = metrics.get("anomalies_detected", 0) + 1
        elif event_type == "restart":
            metrics["auto_restarts"] = metrics.get("auto_restarts", 0) + 1
            metrics["last_restart"] = datetime.now().isoformat(timespec="seconds")
        
        # ステータスを更新
        if status:
            metrics["last_status"] = status
        
        # uptime計算（デーモン起動時刻から現在までの経過時間）
        daemon_start_str = metrics.get("daemon_start_time")
        if daemon_start_str:
            try:
                start_time = datetime.fromisoformat(daemon_start_str.replace("Z", "+00:00"))
                if start_time.tzinfo:
                    start_time = start_time.replace(tzinfo=None)
                now = datetime.now()
                uptime_seconds = (now - start_time).total_seconds()
                metrics["uptime_minutes"] = round(uptime_seconds / 60, 2)
            except Exception as e:
                print(f"[Daemon Metrics] uptime計算エラー: {e}")
        else:
            # デーモン起動時刻が記録されていない場合、現在時刻を記録（初回起動時）
            metrics["daemon_start_time"] = datetime.now().isoformat(timespec="seconds")
            metrics["uptime_minutes"] = 0
        
        # Miniステータスを統合
        mini_data = read_mini_status()
        metrics.update(mini_data)
        
        save_metrics(metrics)
        
    except Exception as e:
        print(f"[Daemon Metrics] メトリクス更新エラー: {e}")


def log_event(message: str) -> None:
    """
    タイムスタンプ付きログ出力（最新MAX_LOG_LINES行を保持）
    
    Args:
        message: ログメッセージ
    """
    try:
        # ISO形式のタイムスタンプ（秒単位）
        timestamp = datetime.now().isoformat(timespec="seconds")
        line = f"[{timestamp}] {message}"
        
        # ログディレクトリを作成
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        
        # 既存ログ読み込み（末尾MAX_LOG_LINES件のみ保持）
        if LOG_PATH.exists():
            try:
                # 既存ログを読み込み（末尾の空行を除去）
                content = LOG_PATH.read_text(encoding="utf-8").rstrip("\n")
                existing_lines = content.split("\n") if content else []
                # 末尾MAX_LOG_LINES行のみ保持
                if len(existing_lines) > MAX_LOG_LINES:
                    lines = existing_lines[-MAX_LOG_LINES:]
                else:
                    lines = existing_lines
            except Exception as e:
                # 読み込みエラー時は空のリストから開始
                print(f"[Daemon] ログ読み込みエラー: {e}")
                lines = []
        else:
            lines = []
        
        # 新しいログ行を追加
        lines.append(line)
        
        # ログファイルに書き込み（末尾に改行を追加）
        LOG_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(message)
        
    except Exception as e:
        print(f"[Daemon Log Error] {e}")


def log_error(message: str, exc: Optional[Exception] = None) -> None:
    """
    エラーログを記録（daemon_logs/errors.log に追記）
    
    Args:
        message: エラーメッセージ
        exc: 例外オブジェクト（オプション）
    """
    try:
        timestamp = datetime.now().isoformat(timespec="seconds")
        error_line = f"[{timestamp}] {message}"
        
        if exc:
            error_line += f"\n  Exception: {type(exc).__name__}: {str(exc)}"
            import traceback
            error_line += f"\n  Traceback:\n{''.join(traceback.format_exception(type(exc), exc, exc.__traceback__))}"
        
        # エラーログディレクトリを作成
        ERROR_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        
        # エラーログファイルに追記
        with open(ERROR_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(error_line + "\n")
        
        # コンソールにも出力
        print(f"[Error Log] {message}")
        if exc:
            print(f"[Error Log] Exception: {type(exc).__name__}: {str(exc)}")
        
    except Exception as e:
        print(f"[Error Log] ⚠️ エラーログ記録エラー: {e}")


def notify_cleanup_to_slack(deleted: int, total_size_mb: float, days: int) -> None:
    """
    バックアップ整理結果をSlackに通知
    
    Args:
        deleted: 削除したファイル数
        total_size_mb: 解放されたサイズ（MB）
        days: 保持期間（日）
    """
    try:
        webhook_url = os.getenv("SLACK_WEBHOOK_URL")
        if not webhook_url:
            print("[Slack] ⚠️ 通知スキップ（SLACK_WEBHOOK_URL 未設定）")
            return
        
        if deleted > 0:
            text = (
                f"🧹 *Backup Cleanup Report*\n"
                f"> Deleted: `{deleted}` files\n"
                f"> Freed: `{total_size_mb:.2f} MB`\n"
                f"> Retention: `{days}` days\n"
                f"_Old backups removed successfully._"
            )
        else:
            text = (
                f"🧼 *Backup Cleanup Report*\n"
                f"> No old backups found\n"
                f"> Retention: `{days}` days"
            )
        
        payload = {
            "text": text
        }
        
        response = requests.post(
            webhook_url,
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
            timeout=10
        )
        
        if response.status_code == 200:
            print(f"[Slack] ✅ Cleanup 通知を送信 ({deleted}件削除, {total_size_mb:.2f}MB)")
        else:
            log_error(f"Cleanup通知失敗: {response.status_code}")
            print(f"[Slack] ⚠️ Cleanup 通知失敗: {response.status_code}")
            
    except Exception as e:
        log_error("Cleanup通知エラー", e)
        print(f"[Slack] ⚠️ Cleanup 通知エラー: {e}")


def send_dashboard_to_slack(dashboard_path: Path) -> None:
    """
    Slack Files Upload APIを使用してダッシュボード画像を送信
    
    Args:
        dashboard_path: ダッシュボード画像のパス
    """
    try:
        # Slack Files Upload APIを使用する場合は、Bot Tokenが必要
        # ここでは、Webhook URLを使用する方法を実装
        # 実際のSlack Files Upload APIを使用する場合は、Bot Tokenを設定する必要があります
        
        webhook_url = os.getenv("SLACK_WEBHOOK_URL")
        if not webhook_url:
            print("[Slack] ⚠️ ダッシュボード送信スキップ（SLACK_WEBHOOK_URL 未設定）")
            return
        
        if not dashboard_path.exists():
            print(f"[Slack] ⚠️ ダッシュボード画像が見つかりません: {dashboard_path}")
            return
        
        # Webhook URLを使用する場合、画像をBase64エンコードして送信
        # ただし、Slack Webhook APIは画像の直接アップロードをサポートしていないため、
        # ここでは、ダッシュボードの生成完了を通知するメッセージを送信
        
        # 実際のSlack Files Upload APIを使用する場合は、以下のコードを使用
        # bot_token = os.getenv("SLACK_BOT_TOKEN")
        # if bot_token:
        #     with open(dashboard_path, "rb") as f:
        #         files = {"file": f}
        #         data = {
        #             "channels": os.getenv("SLACK_CHANNEL", "#general"),
        #             "title": "NoStall Daemon Dashboard",
        #             "initial_comment": "📊 Daily Dashboard Report"
        #         }
        #         headers = {"Authorization": f"Bearer {bot_token}"}
        #         response = requests.post(
        #             "https://slack.com/api/files.upload",
        #             headers=headers,
        #             files=files,
        #             data=data,
        #             timeout=30
        #         )
        #         if response.status_code == 200:
        #             result = response.json()
        #             if result.get("ok"):
        #                 print("[Slack] ✅ ダッシュボードを送信しました。")
        #             else:
        #                 log_error(f"ダッシュボード送信失敗: {result.get('error')}")
        #         else:
        #             log_error(f"ダッシュボード送信失敗: {response.status_code}")
        # else:
        #     print("[Slack] ⚠️ ダッシュボード送信スキップ（SLACK_BOT_TOKEN 未設定）")
        
        # Webhook URLを使用する場合、ダッシュボードの生成完了を通知
        text = (
            f"📊 *Daily Dashboard Generated*\n"
            f"> Dashboard path: `{dashboard_path}`\n"
            f"> Generated at: `{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`\n"
            f"_Dashboard image has been generated successfully._"
        )
        
        payload = {
            "text": text
        }
        
        response = requests.post(
            webhook_url,
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
            timeout=10
        )
        
        if response.status_code == 200:
            print("[Slack] ✅ ダッシュボード生成通知を送信しました。")
        else:
            log_error(f"ダッシュボード通知失敗: {response.status_code}")
            
    except Exception as e:
        log_error("ダッシュボードSlack送信エラー", e)
        print(f"[Slack] ⚠️ ダッシュボードSlack送信エラー: {e}")


def send_daily_summary_to_slack(metrics: Dict, cleanup_info: Tuple[int, float]) -> None:
    """
    Daemon・Mini・バックアップ情報をまとめてSlackに日次報告
    
    Args:
        metrics: 現在のメトリクスデータ
        cleanup_info: (削除件数, 解放MB) のタプル
    """
    try:
        webhook_url = os.getenv("SLACK_WEBHOOK_URL")
        if not webhook_url:
            print("[Slack] ⚠️ 通知スキップ（SLACK_WEBHOOK_URL 未設定）")
            return
        
        deleted, freed_mb = cleanup_info
        uptime_h = metrics.get("uptime_minutes", 0) / 60
        mini_status = metrics.get("mini_status", "unknown")
        anomalies = metrics.get("anomalies_detected", 0)
        restarts = metrics.get("auto_restarts", 0)
        checks = metrics.get("total_checks", 0)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        
        text = (
            f"🧩 *Daily Summary Report ({timestamp})*\n"
            f"> 🩵 *Mini status:* `{mini_status}`\n"
            f"> 🕒 *Daemon uptime:* `{uptime_h:.1f} h`\n"
            f"> 🔄 *Restarts:* `{restarts}` | ⚠️ *Anomalies:* `{anomalies}` | 🔍 *Checks:* `{checks}`\n"
            f"> 💾 *Backup cleanup:* `{deleted}` files, `{freed_mb:.2f} MB` freed\n"
            f"_System health summary completed._"
        )
        
        payload = {
            "text": text
        }
        
        response = requests.post(
            webhook_url,
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
            timeout=10
        )
        
        if response.status_code == 200:
            print("[Slack] ✅ 日次サマリーを送信しました。")
        else:
            log_error(f"日次サマリー通知失敗: {response.status_code}")
            print(f"[Slack] ⚠️ 日次サマリー通知失敗: {response.status_code}")
            
    except Exception as e:
        log_error("日次サマリー通知エラー", e)
        print(f"[Slack] ⚠️ 日次サマリー通知エラー: {e}")


def cleanup_old_backups(days: int = 30) -> Tuple[int, float]:
    """
    指定日数より古いバックアップを削除
    
    Args:
        days: 保持期間（日）。デフォルト: 30日
    
    Returns:
        (削除件数, 解放MB) のタプル
    """
    try:
        if not BACKUP_DIR.exists():
            return (0, 0.0)
        
        cutoff = datetime.now() - timedelta(days=days)
        deleted = 0
        total_size = 0
        
        for backup_file in BACKUP_DIR.glob("metrics_*.json"):
            try:
                # ファイルの更新日時を取得
                mtime = datetime.fromtimestamp(backup_file.stat().st_mtime)
                
                # カットオフ日時より古い場合は削除
                if mtime < cutoff:
                    file_size = backup_file.stat().st_size
                    backup_file.unlink()
                    deleted += 1
                    total_size += file_size
                    log_event(f"[Cleanup] 🗑️ 古いバックアップを削除: {backup_file.name} ({mtime.strftime('%Y-%m-%d')})")
            except Exception as e:
                log_event(f"[Cleanup] ⚠️ {backup_file.name} の削除中にエラー: {e}")
        
        # サイズをMBに変換
        total_size_mb = total_size / (1024 * 1024) if total_size > 0 else 0.0
        
        if deleted > 0:
            log_event(f"[Cleanup] 🧹 古いバックアップを {deleted} 件削除しました（{days}日より前、合計 {total_size_mb:.2f} MB）")
        else:
            log_event(f"[Cleanup] ✅ 削除対象なし（保持期間: {days}日）")
        
        # Slack通知を送信
        notify_cleanup_to_slack(deleted, total_size_mb, days)
        
        return (deleted, total_size_mb)
            
    except Exception as e:
        log_event(f"[Cleanup] ⚠️ クリーンアップエラー: {e}")
        return (0, 0.0)


def backup_metrics() -> None:
    """
    metrics.json を日付付きでバックアップ
    
    バックアップ先: no_stall_ai/daemon_logs/metrics_archive/metrics_YYYY-MM-DD.json
    """
    try:
        src = METRICS_PATH
        dst_dir = BACKUP_DIR
        
        # バックアップディレクトリを作成
        dst_dir.mkdir(parents=True, exist_ok=True)
        
        # ソースファイルが存在しない場合はスキップ
        if not src.exists():
            log_event("[Backup] ⚠️ メトリクスファイルが存在しません。バックアップをスキップします。")
            return
        
        # 日付付きファイル名を生成
        date_str = datetime.now().strftime("%Y-%m-%d")
        dst = dst_dir / f"metrics_{date_str}.json"
        
        # バックアップを実行
        shutil.copy2(src, dst)
        
        log_event(f"[Backup] ✅ metrics.json → {dst.name}")
        
        # 古いバックアップを自動削除（30日より前）
        cleanup_info = cleanup_old_backups(days=30)
        
        # メトリクスを読み込み
        metrics = load_metrics()
        
        # 日次サマリーをSlackに送信
        send_daily_summary_to_slack(metrics, cleanup_info)
        
    except Exception as e:
        log_event(f"[Backup] ⚠️ バックアップエラー: {e}")


def start_backup_loop(interval_minutes: int = 1440) -> threading.Thread:
    """
    一定間隔でバックアップを実行するスレッドを開始
    
    Args:
        interval_minutes: バックアップ間隔（分）。デフォルト: 1440分（24時間）
    
    Returns:
        実行中のスレッドオブジェクト
    """
    def loop():
        # 初回バックアップを実行
        backup_metrics()
        
        # 以降、指定間隔ごとにバックアップを実行
        while True:
            try:
                time.sleep(interval_minutes * 60)  # 分を秒に変換
                backup_metrics()
            except Exception as e:
                log_event(f"[Backup Loop] ⚠️ バックアップループエラー: {e}")
                time.sleep(60)  # エラー時は1分待機して再試行
    
    thread = threading.Thread(target=loop, daemon=True)
    thread.start()
    log_event(f"[Backup] 🧾 バックアップループを開始しました（間隔: {interval_minutes}分）")
    return thread


def restart_flux() -> None:
    """
    Flux Proを再起動する

    Args:
        None
    """
    try:
        log_event("[Daemon] Flux Pro再起動中...")

        # プロジェクトルートを取得
        project_root = Path(__file__).resolve().parents[1]
        script_path = project_root / "no_stall_ai" / "no_stall" / "auto_pdca.py"

        if not script_path.exists():
            log_event(f"[Daemon] ⚠️ スクリプトが見つかりません: {script_path}")
            return

        # Flux Proを再起動
        result = subprocess.run(
            [sys.executable, str(script_path), "--run"],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            timeout=300,  # 5分のタイムアウト
        )

        if result.returncode == 0:
            log_event("[Daemon] ✅ Flux Pro再起動完了。")
        else:
            log_event(f"[Daemon] ⚠️ 再起動失敗 (終了コード: {result.returncode})")
            if result.stderr:
                log_event(f"[Daemon] エラー出力: {result.stderr}")

    except subprocess.TimeoutExpired:
        log_event("[Daemon] ⚠️ 再起動がタイムアウトしました。")
    except Exception as e:
        log_event(f"[Daemon] ⚠️ 再起動失敗: {e}")


def monitor_loop(
    check_interval: Optional[int] = None,
    timeout_minutes: Optional[int] = None,
    status_path: Optional[Path] = None
) -> None:
    """
    Miniステータスを監視するメインループ

    Args:
        check_interval: チェック間隔（秒）（未指定時は設定ファイルから読み込み）
        timeout_minutes: タイムアウト時間（分）（未指定時は設定ファイルから読み込み）
        status_path: ステータスファイルのパス（未指定時は自動検出）
    """
    # 設定値を使用（引数が指定されていない場合はグローバル設定を使用）
    if check_interval is None:
        check_interval = CHECK_INTERVAL
    if timeout_minutes is None:
        timeout_minutes = TIMEOUT_MINUTES

    if status_path is None:
        status_path = Path(__file__).parent / "mini_logs" / "mini_status.json"

    timeout_delta = timedelta(minutes=timeout_minutes)
    last_timestamp = None
    last_status = None
    
    # デーモン起動時刻を記録（新しい起動時刻を強制的に設定）
    daemon_start_time = datetime.now()
    metrics = load_metrics()
    metrics["daemon_start_time"] = daemon_start_time.isoformat(timespec="seconds")
    metrics["uptime_minutes"] = 0  # 起動直後は0分
    save_metrics(metrics)
    
    # 定期報告用の変数
    last_metrics_report_time = datetime.now()
    metrics_report_interval = timedelta(minutes=METRICS_REPORT_INTERVAL_MINUTES)

    log_event("🧩 NoStall Daemon 起動。Miniの監視を開始します。")
    log_event(f"[Daemon] 監視間隔: {check_interval}秒, タイムアウト: {timeout_minutes}分")
    log_event(f"[Daemon] 監視対象: {status_path}")
    log_event(f"[Daemon] Slack通知: {ENABLE_SLACK}, 再起動: {ENABLE_RESTART}")
    log_event(f"[Daemon] メトリクス定期報告: {METRICS_REPORT_INTERVAL_MINUTES}分ごと")

    try:
        while True:
            data = read_status(status_path)

            if data is None:
                # ステータスファイルが存在しない、または読み込み失敗
                log_event("[Daemon] ⚠️ ステータスファイルが見つかりません。")
                # メトリクス更新（チェック回数のみ）
                update_metrics("check")
                time.sleep(check_interval)
                continue

            try:
                # タイムスタンプを解析
                ts_str = data.get("timestamp", "")
                if isinstance(ts_str, str):
                    # ISO形式のタイムスタンプを解析
                    try:
                        # ISO形式のタイムスタンプを解析
                        ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                        
                        # タイムゾーン情報を削除してナイーブなdatetimeに変換
                        if ts.tzinfo:
                            ts = ts.replace(tzinfo=None)
                    except ValueError:
                        # フォールバック: 文字列形式のタイムスタンプ
                        log_event(f"[Daemon] ⚠️ タイムスタンプ解析失敗: {ts_str}")
                        time.sleep(check_interval)
                        continue
                else:
                    log_event(f"[Daemon] ⚠️ 無効なタイムスタンプ形式: {ts_str}")
                    time.sleep(check_interval)
                    continue

                # 経過時間を計算（ナイーブなdatetimeで計算）
                now = datetime.now()
                diff = now - ts

                status = data.get("status", "unknown")
                source = data.get("source", "unknown")

                # 異常検出: ステータスが "cycle_complete" でない、またはタイムアウト
                is_abnormal_status = status != "cycle_complete"
                is_timeout = diff > timeout_delta

                # メトリクス更新（すべてのチェックで更新）
                if is_abnormal_status or is_timeout:
                    # 異常検出時は異常検出メトリクスを更新
                    update_metrics("anomaly", status=status)
                else:
                    # 正常状態時は正常チェックメトリクスを更新
                    update_metrics("check", status=status)

                if is_abnormal_status or is_timeout:
                    # 経過時間を文字列形式に変換
                    elapsed_str = str(diff)
                    if hasattr(diff, 'total_seconds'):
                        total_seconds = int(diff.total_seconds())
                        hours = total_seconds // 3600
                        minutes = (total_seconds % 3600) // 60
                        seconds = total_seconds % 60
                        elapsed_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
                    
                    log_event(
                        f"[警告] ステータス異常検出: status={status}, "
                        f"経過時間={elapsed_str}, ソース={source}"
                    )

                    # Slack通知（設定で有効な場合のみ）
                    if ENABLE_SLACK:
                        # 対応アクションを決定
                        if is_timeout:
                            title = "監視ループ内でタイムアウトを検出しました。"
                            action_str = "再起動実施" if ENABLE_RESTART else "監視継続"
                        else:
                            title = f"ステータス異常を検出しました: {status}"
                            action_str = "再起動実施" if ENABLE_RESTART else "監視継続"
                        
                        notify_slack_daemon(
                            title=title,
                            status=status,
                            elapsed=elapsed_str,
                            source=source,
                            action=action_str
                        )
                        
                        # 異常検出後メトリクスを送信
                        metrics = load_metrics()
                        send_metrics_to_slack(
                            metrics,
                            title="⚠️ NoStall Daemon 異常検出後メトリクス"
                        )
                    else:
                        log_event("[Daemon] Slack通知は設定で無効化されています。")

                    # Flux再起動（設定で有効な場合のみ）
                    if ENABLE_RESTART:
                        restart_flux()
                        # メトリクス更新（再起動）
                        update_metrics("restart", status=status)
                        
                        # 再起動後メトリクスを送信（Slack通知が有効な場合のみ）
                        if ENABLE_SLACK:
                            metrics = load_metrics()
                            send_metrics_to_slack(
                                metrics,
                                title="🔄 NoStall Daemon 再起動後メトリクス"
                            )
                    else:
                        log_event("[Daemon] Flux再起動は設定で無効化されています。")

                    # 連続エラーを防ぐため、少し待機
                    time.sleep(check_interval * 2)
                else:
                    # 正常状態: ステータスが更新された場合のみログ出力
                    if last_timestamp != ts_str or last_status != status:
                        log_event(
                            f"[Daemon] ✅ 正常状態: status={status}, "
                            f"経過時間={diff}, ソース={source}"
                        )
                        last_timestamp = ts_str
                        last_status = status
                    # メトリクスは上記で既に更新済み

            except Exception as e:
                log_event(f"[Daemon] ⚠️ ステータス解析エラー: {e}")
                time.sleep(check_interval)
                continue

            # 定期メトリクス報告（設定で有効な場合のみ）
            if ENABLE_SLACK:
                now = datetime.now()
                time_since_last_report = now - last_metrics_report_time
                if time_since_last_report >= metrics_report_interval:
                    metrics = load_metrics()
                    send_metrics_to_slack(metrics, title="🧭 NoStall Daemon 定期メトリクス報告")
                    last_metrics_report_time = now

            # 監視間隔待機
            time.sleep(check_interval)

    except KeyboardInterrupt:
        log_event("🛑 Daemon 停止要求を受信。終了します。")
        raise
    except Exception as e:
        log_event(f"[Daemon] ⚠️ 予期しないエラー: {e}")
        raise


def rotate_scheduler_log(max_lines: int = 1000) -> None:
    """
    スケジュールログをローテーション（最新max_lines行のみ保持）
    
    Args:
        max_lines: 保持する最大行数。デフォルト: 1000
    """
    try:
        if not SCHEDULER_LOG_PATH.exists():
            return
        
        # ログファイルを読み込み
        content = SCHEDULER_LOG_PATH.read_text(encoding="utf-8").rstrip("\n")
        lines = content.split("\n") if content else []
        
        # 行数が超過している場合、最新max_lines行のみ保持
        if len(lines) > max_lines:
            lines = lines[-max_lines:]
            SCHEDULER_LOG_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
            log_event(f"[Scheduler Log] ログローテーション: {max_lines} 行に削減")
        
    except Exception as e:
        log_error("スケジュールログローテーションエラー", e)


def log_scheduler_event(message: str) -> None:
    """
    スケジュールログを記録
    
    Args:
        message: ログメッセージ
    """
    try:
        # ログローテーションを実行（1000行を超える場合）
        rotate_scheduler_log(max_lines=1000)
        
        timestamp = datetime.now().isoformat(timespec="seconds")
        line = f"[{timestamp}] {message}"
        
        SCHEDULER_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        
        # ログファイルに追記
        with open(SCHEDULER_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        
        # コンソールにも出力
        print(f"[Scheduler Log] {message}")
        
    except Exception as e:
        log_error("スケジュールログ記録エラー", e)


def validate_config_time(time_str: str) -> str:
    """
    設定時刻を検証し、不正な場合は "09:00" にフォールバック
    
    Args:
        time_str: 時刻文字列（HH:MM形式）
    
    Returns:
        検証済み時刻文字列（不正な場合は "09:00"）
    """
    try:
        # HH:MM形式の検証
        if not time_str or not isinstance(time_str, str):
            log_event(f"[Config] ⚠️ 無効な時刻設定: {time_str} → 09:00 にフォールバック")
            return "09:00"
        
        # コロンで分割
        parts = time_str.split(":")
        if len(parts) != 2:
            log_event(f"[Config] ⚠️ 無効な時刻形式: {time_str} → 09:00 にフォールバック")
            return "09:00"
        
        # 時と分を整数に変換
        hour = int(parts[0])
        minute = int(parts[1])
        
        # 範囲チェック
        if not (0 <= hour <= 23) or not (0 <= minute <= 59):
            log_event(f"[Config] ⚠️ 時刻範囲外: {time_str} → 09:00 にフォールバック")
            return "09:00"
        
        # 正常な場合、そのまま返す
        return time_str
        
    except (ValueError, AttributeError) as e:
        log_error(f"時刻設定検証エラー: {time_str}", e)
        log_event(f"[Config] ⚠️ 時刻設定検証エラー: {time_str} → 09:00 にフォールバック")
        return "09:00"


def schedule_daily_summary(schedule_time: str = "09:00") -> Optional[threading.Thread]:
    """
    毎日指定時刻に日次サマリーを送信するスケジュールを開始
    
    Args:
        schedule_time: スケジュール時刻（HH:MM形式）。デフォルト: "09:00"
    
    Returns:
        実行中のスレッドオブジェクト（scheduleが利用できない場合はNone）
    """
    # 時刻を検証
    validated_time = validate_config_time(schedule_time)
    if validated_time != schedule_time:
        schedule_time = validated_time
    
    if not HAS_SCHEDULE:
        log_event("[Scheduler] ⚠️ schedule ライブラリがインストールされていないため、スケジュール機能をスキップします。")
        log_event("[Scheduler] 💡 インストール方法: pip install schedule")
        log_scheduler_event("⚠️ schedule ライブラリがインストールされていません")
        return None
    
    def job():
        """スケジュール実行されるジョブ"""
        try:
            log_scheduler_event("⏰ 日次サマリー送信を開始")
            log_event(f"[Scheduler] ⏰ 日次サマリー送信を開始（{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}）")
            metrics = load_metrics()
            
            # クリーンアップを実行（バックアップと統合されたクリーンアップとは別に実行）
            # スケジュール実行時は、バックアップとは独立してクリーンアップを実行
            cleanup_info = cleanup_old_backups(days=30)
            
            # ダッシュボードを生成
            try:
                # dashboard_cli_free.py をインポート
                import sys
                project_root = Path(__file__).parent.parent.parent
                dashboard_module_path = project_root / "flux_pro" / "reports" / "dashboard_cli_free.py"
                
                if dashboard_module_path.exists():
                    # モジュールをインポート
                    sys.path.insert(0, str(dashboard_module_path.parent))
                    from dashboard_cli_free import generate_dashboard
                    
                    # ダッシュボードを生成
                    dashboard_output_path = project_root / "flux_pro" / "reports" / "dashboard.png"
                    dashboard_success = generate_dashboard(
                        metrics_path=METRICS_PATH,
                        scheduler_log_path=SCHEDULER_LOG_PATH,
                        errors_log_path=ERROR_LOG_PATH,
                        output_path=dashboard_output_path,
                        project_root=project_root
                    )
                    
                    if dashboard_success:
                        log_event(f"[Dashboard] ✅ ダッシュボードを生成しました: {dashboard_output_path}")
                        log_scheduler_event("✅ ダッシュボード生成完了")
                    else:
                        log_event("[Dashboard] ⚠️ ダッシュボード生成に失敗しました")
                        log_scheduler_event("⚠️ ダッシュボード生成失敗")
                else:
                    log_event(f"[Dashboard] ⚠️ ダッシュボードモジュールが見つかりません: {dashboard_module_path}")
            except Exception as e:
                log_error("ダッシュボード生成エラー", e)
                log_event(f"[Dashboard] ⚠️ ダッシュボード生成エラー: {e}")
            
            # 日次サマリーを送信
            send_daily_summary_to_slack(metrics, cleanup_info)
            
            # ダッシュボードをSlackに送信（オプション）
            try:
                dashboard_output_path = project_root / "flux_pro" / "reports" / "dashboard.png"
                if dashboard_output_path.exists():
                    send_dashboard_to_slack(dashboard_output_path)
            except Exception as e:
                log_error("ダッシュボードSlack送信エラー", e)
                log_event(f"[Dashboard] ⚠️ ダッシュボードSlack送信エラー: {e}")
            
            log_scheduler_event("✅ 日次サマリー送信完了")
            log_event("[Scheduler] ✅ 日次サマリー送信完了")
        except Exception as e:
            log_error("日次サマリー送信エラー", e)
            log_scheduler_event(f"⚠️ 日次サマリー送信エラー: {e}")
            log_event(f"[Scheduler] ⚠️ 日次サマリー送信エラー: {e}")
    
    try:
        # スケジュールを設定
        schedule.every().day.at(schedule_time).do(job)
        log_event(f"[Scheduler] ⏰ 日次サマリー送信スケジュールを開始（毎日 {schedule_time}）")
        log_scheduler_event(f"⏰ 日次サマリー送信スケジュールを開始（毎日 {schedule_time}）")
        
        # バックグラウンドループ
        def loop():
            """スケジュール実行ループ"""
            while True:
                try:
                    schedule.run_pending()
                    time.sleep(60)  # 1分ごとにチェック
                except Exception as e:
                    log_error("スケジュールループエラー", e)
                    log_scheduler_event(f"⚠️ スケジュールループエラー: {e}")
                    log_event(f"[Scheduler] ⚠️ スケジュールループエラー: {e}")
                    time.sleep(60)
        
        thread = threading.Thread(target=loop, daemon=True)
        thread.start()
        return thread
        
    except Exception as e:
        log_error("スケジュール設定エラー", e)
        log_scheduler_event(f"⚠️ スケジュール設定エラー: {e}")
        log_event(f"[Scheduler] ⚠️ スケジュール設定エラー: {e}")
        return None


def acquire_lock() -> bool:
    """
    ロックファイルを取得（二重起動防止）
    
    Returns:
        ロック取得成功時はTrue、失敗時はFalse
    """
    try:
        if LOCK_FILE.exists():
            # 既存のロックファイルのPIDを確認
            try:
                old_pid = int(LOCK_FILE.read_text(encoding="utf-8").strip())
                # プロセスが存在するか確認（Windows）
                if sys.platform == "win32":
                    try:
                        result = subprocess.run(
                            ["tasklist", "/FI", f"PID eq {old_pid}", "/FO", "CSV", "/NH"],
                            capture_output=True,
                            text=True,
                            timeout=5,
                            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
                        )
                        # CSV形式で出力されるため、PIDが含まれているか確認
                        if result.returncode == 0 and result.stdout.strip():
                            # 出力がある場合、プロセスが存在する
                            lines = result.stdout.strip().split("\n")
                            for line in lines:
                                if line and str(old_pid) in line:
                                    print(f"[Daemon] ⚠️ 既に起動中の可能性（PID: {old_pid}）")
                                    return False
                    except Exception:
                        pass
                else:
                    # Linux/Macの場合
                    try:
                        # プロセスの存在確認（シグナル0を送信）
                        os.kill(old_pid, 0)
                        print(f"[Daemon] ⚠️ 既に起動中の可能性（PID: {old_pid}）")
                        return False
                    except (ProcessLookupError, OSError):
                        # プロセスが存在しない場合は古いロックファイルを削除
                        pass
            except Exception:
                pass
            
            # 古いロックファイルを削除
            try:
                LOCK_FILE.unlink()
            except Exception:
                pass
        
        # ロックファイルを作成
        LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
        LOCK_FILE.write_text(str(os.getpid()), encoding="utf-8")
        print(f"[Daemon] 🔒 ロックファイルを取得しました（PID: {os.getpid()}）")
        return True
        
    except Exception as e:
        print(f"[Daemon] ⚠️ ロックファイル取得エラー: {e}")
        return False


def release_lock() -> None:
    """ロックファイルを解放"""
    try:
        if LOCK_FILE.exists():
            LOCK_FILE.unlink()
            print("[Daemon] 🔓 ロックファイルを解放しました")
    except Exception as e:
        print(f"[Daemon] ⚠️ ロックファイル解放エラー: {e}")


def start_mini_health_check_loop(interval_minutes: int = 1) -> threading.Thread:
    """
    Mini心拍異常検知ループを開始
    
    Args:
        interval_minutes: チェック間隔（分）。デフォルト: 1分
    
    Returns:
        実行中のスレッドオブジェクト
    """
    def loop():
        """Mini心拍異常検知ループ"""
        while True:
            try:
                # 単一のMiniインスタンスを監視（既存の機能）
                check_mini_health()
                
                # Mini群を監視（新機能）
                try:
                    import importlib.util
                    mini_monitor_path = Path(__file__).parent / "mini_monitor.py"
                    if mini_monitor_path.exists():
                        spec = importlib.util.spec_from_file_location("mini_monitor", mini_monitor_path)
                        mini_monitor = importlib.util.module_from_spec(spec)
                        sys.path.insert(0, str(Path(__file__).parent))
                        spec.loader.exec_module(mini_monitor)
                        
                        # Mini群のステータスを収集
                        mini_status = mini_monitor.collect_mini_status()
                        
                        # 異常を検出した場合に通知
                        if mini_status:
                            mini_monitor.notify_mini_anomalies(mini_status)
                except Exception as e:
                    # Mini群監視のエラーはログに記録するが、ループは継続
                    log_error("Mini群監視エラー", e)
                
                time.sleep(interval_minutes * 60)  # 分を秒に変換
            except Exception as e:
                log_error("Mini心拍異常検知ループエラー", e)
                time.sleep(60)  # エラー時は1分待機して再試行
    
    thread = threading.Thread(target=loop, daemon=True)
    thread.start()
    log_event(f"[Mini Health] 🩺 Mini心拍異常検知ループを開始しました（間隔: {interval_minutes}分）")
    return thread


def main():
    """メインエントリーポイント"""
    try:
        # 設定時刻を検証
        validated_time = validate_config_time(DAILY_SUMMARY_TIME)
        if validated_time != DAILY_SUMMARY_TIME:
            log_event(f"[Config] ⚠️ daily_summary_time を {validated_time} に修正しました")
        
        # バックアップループを開始（24時間ごと）
        start_backup_loop(interval_minutes=1440)
        
        # Mini心拍異常検知ループを開始（1分ごと）
        start_mini_health_check_loop(interval_minutes=1)
        
        # 日次サマリー送信スケジュールを開始（検証済み時刻を使用）
        schedule_daily_summary(schedule_time=validated_time)
        
        # 設定ファイルから読み込んだ値を使用（引数なしで呼び出す）
        monitor_loop()
    except KeyboardInterrupt:
        print("\n[Daemon] デーモンを停止しました。")
        sys.exit(0)
    except Exception as e:
        log_error("デーモンエラー", e)
        log_event(f"[Daemon] ⚠️ デーモンエラー: {e}")
        sys.exit(1)


if __name__ == "__main__":
    # ロックファイルを取得
    if not acquire_lock():
        print("[Daemon] ❌ ロックファイルの取得に失敗しました。既に起動中の可能性があります。")
        sys.exit(1)
    
    try:
        main()
    finally:
        # ロックファイルを解放
        release_lock()

