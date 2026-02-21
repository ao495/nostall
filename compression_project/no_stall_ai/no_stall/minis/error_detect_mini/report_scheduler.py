"""
report_scheduler.py
Auto-Heal Report Scheduler

週次・日次のレポートを自動生成するスケジューラ
"""
import json
import logging
import os
import time
from pathlib import Path
from datetime import datetime
from typing import Optional

try:
    import schedule
    SCHEDULE_AVAILABLE = True
except ImportError:
    SCHEDULE_AVAILABLE = False
    logging.warning("[ReportScheduler] schedule module not available. Install with: pip install schedule")

from .report_core import load_error_history, generate_weekly_report, generate_daily_report

logger = logging.getLogger("error_detect_mini")
logger.setLevel(logging.INFO)

# パス設定
BASE_DIR = Path(__file__).resolve().parents[4]  # compression_projectまで
ERROR_HISTORY_PATH = BASE_DIR / "no_stall_ai" / "no_stall" / "minis" / "error_detect_mini" / "error_history.jsonl"
SAVE_DIR = BASE_DIR / "no_stall_ai" / "no_stall" / "reports" / "auto_heal"


def ensure_save_dir():
    """保存ディレクトリを確保"""
    SAVE_DIR.mkdir(parents=True, exist_ok=True)


def run_weekly_report():
    """週次レポートを生成して保存"""
    try:
        ensure_save_dir()
        
        if not ERROR_HISTORY_PATH.exists():
            logger.warning(f"[ReportScheduler] Error history not found: {ERROR_HISTORY_PATH}")
            return
        
        data = load_error_history(ERROR_HISTORY_PATH)
        report = generate_weekly_report(data, days=7)
        
        filename = f"auto_heal_weekly_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        filepath = SAVE_DIR / filename
        
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2, default=str)
        
        logger.info(f"[ReportScheduler] Weekly report generated: {filepath}")
        print(f"[Auto-Heal Report] Generated: {filepath}")
        
    except Exception as e:
        logger.error(f"[ReportScheduler] Failed to generate weekly report: {e}", exc_info=True)


def run_daily_report():
    """日次レポートを生成して保存"""
    try:
        ensure_save_dir()
        
        if not ERROR_HISTORY_PATH.exists():
            logger.warning(f"[ReportScheduler] Error history not found: {ERROR_HISTORY_PATH}")
            return
        
        data = load_error_history(ERROR_HISTORY_PATH)
        report = generate_daily_report(data)
        
        filename = f"auto_heal_daily_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        filepath = SAVE_DIR / filename
        
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2, default=str)
        
        logger.info(f"[ReportScheduler] Daily report generated: {filepath}")
        print(f"[Auto-Heal Report] Generated: {filepath}")
        
    except Exception as e:
        logger.error(f"[ReportScheduler] Failed to generate daily report: {e}", exc_info=True)


def run_custom_report(days: int = 7):
    """カスタム期間のレポートを生成して保存"""
    try:
        ensure_save_dir()
        
        if not ERROR_HISTORY_PATH.exists():
            logger.warning(f"[ReportScheduler] Error history not found: {ERROR_HISTORY_PATH}")
            return
        
        data = load_error_history(ERROR_HISTORY_PATH)
        report = generate_weekly_report(data, days=days)
        
        filename = f"auto_heal_custom_{days}days_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        filepath = SAVE_DIR / filename
        
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2, default=str)
        
        logger.info(f"[ReportScheduler] Custom report ({days} days) generated: {filepath}")
        print(f"[Auto-Heal Report] Generated: {filepath}")
        
    except Exception as e:
        logger.error(f"[ReportScheduler] Failed to generate custom report: {e}", exc_info=True)


def run_policy_update():
    """ポリシー最適化を実行"""
    try:
        import requests
        response = requests.post(
            "http://127.0.0.1:8314/optimize",
            timeout=30
        )
        if response.status_code == 200:
            result = response.json()
            logger.info(f"[ReportScheduler] Policy update completed: {result.get('status')}")
            print(f"[Auto-Heal Policy] Updated: {result.get('status')}")
        else:
            logger.warning(f"[ReportScheduler] Policy update failed: {response.status_code}")
    except Exception as e:
        logger.warning(f"[ReportScheduler] Failed to run policy update: {e}")


def run_experience_training():
    """経験学習を実行"""
    try:
        import requests
        response = requests.post(
            "http://127.0.0.1:8314/train_experience",
            params={"limit": 20, "days": 7},
            timeout=60
        )
        if response.status_code == 200:
            result = response.json()
            if result.get("status") == "trained":
                cases = result.get("cases_analyzed", 0)
                rules = len(result.get("new_rules", []))
                logger.info(f"[ReportScheduler] Experience training completed: {cases} cases, {rules} new rules")
                print(f"[Experience Training] Completed: {cases} cases analyzed, {rules} new rules generated")
            else:
                logger.info(f"[ReportScheduler] Experience training: {result.get('message', 'no failures')}")
        else:
            logger.warning(f"[ReportScheduler] Experience training failed: {response.status_code}")
    except Exception as e:
        logger.warning(f"[ReportScheduler] Failed to run experience training: {e}")


def start_scheduler(weekly: bool = True, daily: bool = False, policy_update: bool = True, experience_training: bool = True):
    """
    スケジューラを開始
    
    Args:
        weekly: 週次レポートを有効化（毎週日曜23:00）
        daily: 日次レポートを有効化（毎日23:00）
        policy_update: ポリシー更新を有効化（毎週月曜00:00）
        experience_training: 経験学習を有効化（毎週月曜00:30）
    """
    if not SCHEDULE_AVAILABLE:
        logger.error("[ReportScheduler] schedule module not available. Install with: pip install schedule")
        return
    
    ensure_save_dir()
    
    if weekly:
        schedule.every().sunday.at("23:00").do(run_weekly_report)
        logger.info("[ReportScheduler] Weekly report scheduled: Every Sunday at 23:00")
    
    if daily:
        schedule.every().day.at("23:00").do(run_daily_report)
        logger.info("[ReportScheduler] Daily report scheduled: Every day at 23:00")
    
    if policy_update:
        schedule.every().monday.at("00:00").do(run_policy_update)
        logger.info("[ReportScheduler] Policy update scheduled: Every Monday at 00:00")
    
    if experience_training:
        schedule.every().monday.at("00:30").do(run_experience_training)
        logger.info("[ReportScheduler] Experience training scheduled: Every Monday at 00:30")
    
    logger.info("🗓️ Auto-Heal Report Scheduler started.")
    print("🗓️ Auto-Heal Report Scheduler started.")
    
    # 初回実行（即座に）
    if weekly:
        run_weekly_report()
    
    # スケジューラループ
    while True:
        schedule.run_pending()
        time.sleep(60)  # 1分ごとにチェック


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Auto-Heal Report Scheduler")
    parser.add_argument("--weekly", action="store_true", help="Enable weekly reports (Sunday 23:00)")
    parser.add_argument("--daily", action="store_true", help="Enable daily reports (23:00)")
    parser.add_argument("--policy", action="store_true", help="Enable policy updates (Monday 00:00)")
    parser.add_argument("--experience", action="store_true", help="Enable experience training (Monday 00:30)")
    parser.add_argument("--once", action="store_true", help="Generate report once and exit")
    parser.add_argument("--days", type=int, default=7, help="Days for custom report (with --once)")
    
    args = parser.parse_args()
    
    if args.once:
        # 一度だけ実行
        if args.days == 1:
            run_daily_report()
        else:
            run_custom_report(days=args.days)
    else:
        # スケジューラとして起動
        start_scheduler(
            weekly=args.weekly or True,
            daily=args.daily,
            policy_update=args.policy or True,
            experience_training=args.experience or True
        )

