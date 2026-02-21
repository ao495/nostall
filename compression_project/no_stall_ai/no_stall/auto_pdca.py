# Fully automated, scheduled PDCA cycle controller.

# This module requires: pip install schedule
import argparse
import os
import subprocess
import schedule
import time
import json
from datetime import datetime
from pathlib import Path
import sys

CONFIG_PATH = Path(__file__).resolve().parents[1] / "configs" / "auto_cycle_config.json"


# Ensure the project root is importable
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from no_stall.pdca import PDCAController
from no_stall.router import NoStallRouter
from no_stall.dummy_scorer import DummyScorer
from no_stall.dummy_loop_detector import DummyLoopDetector
from no_stall.dummy_policy import DummyPolicy
from no_stall.dummy_checkpoint_manager import DummyCheckpointManager

# Ensure flux_pro package is importable when running this module directly
import sys as _sys, os as _os
_sys.path.append(_os.path.abspath(_os.path.join(_os.path.dirname(__file__), "../..")))
from flux_pro.reports.dashboard_builder import build_dashboard


def load_auto_config(config_path: Path | str = CONFIG_PATH) -> dict:
    """設定ファイルを読み込み、デフォルト値で補完して返す。"""
    default_config = {
        "loop_limit": 3,
        "score_threshold": 0.05,
        "report_base_path": "flux_pro/reports",
        "enable_flux_report": True,
        "archive_after_cycles": 10,
        "interval_sec": 1800,
        "resume_time": None,
    }

    path = Path(config_path)
    if not path.exists():
        print(f"[AutoPDCA] Config not found at {path}, using defaults: {default_config}")
        return default_config

    try:
        with path.open("r", encoding="utf-8") as f:
            user_config = json.load(f)
        merged = {**default_config, **user_config}
        print(f"[AutoPDCA] Loaded config: {merged}")
        return merged
    except Exception as exc:
        print(f"[AutoPDCA] Failed to load config ({exc}), using defaults.")
        return default_config


def create_cycle_folder(base_path: str | Path = "flux_pro/reports", cycle_id: int | None = None) -> Path:
    """
    Create a dated output directory for the given cycle.
    Example: reports/2025-11-07_cycle-005/
    """
    date_str = datetime.now().strftime("%Y-%m-%d")
    if cycle_id is not None:
        folder_name = f"{date_str}_cycle-{int(cycle_id):03d}"
    else:
        folder_name = date_str
    path = Path(base_path) / folder_name
    path.mkdir(parents=True, exist_ok=True)
    print(f"[AutoPDCA] Created report folder: {path}")
    return path

class AutoPDCA:
    """Manages a fully automated, scheduled PDCA loop."""

    def __init__(
        self,
        router: NoStallRouter,
        *,
        config: dict | None = None,
        config_path: Path | str | None = None,
        interval_sec: int = 1800,
        max_no_improve: int = 3,
        resume_time: str | None = None,
    ):
        self.config = config if config is not None else load_auto_config(config_path or CONFIG_PATH)
        self.pdca_controller = PDCAController(router, log_path=router.logger.path, encryption_key=router.logger.encryption_key)
        self.interval_sec = int(self.config.get("interval_sec", interval_sec))
        self.max_no_improve = int(self.config.get("loop_limit", max_no_improve))
        self.score_threshold = float(self.config.get("score_threshold", 0.05))
        self.report_base_path = self.config.get("report_base_path", "flux_pro/reports")
        self.enable_flux_report = bool(self.config.get("enable_flux_report", True))
        self.archive_after_cycles = int(self.config.get("archive_after_cycles", 10))
        self.resume_time = self.config.get("resume_time", resume_time)
        self.state_path = Path(".pdca_state.json")
        self.state = self._load_state()
        self.logger = router.logger
        self.notifier = router.notifier

    def _load_state(self) -> dict:
        """Loads the PDCA state from a JSON file."""
        if self.state_path.exists():
            try:
                with self.state_path.open("r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                pass
        return {"cycles_run": 0, "no_improvement_streak": 0, "paused": False}

    def _save_state(self):
        """Saves the current state to a JSON file."""
        with self.state_path.open("w", encoding="utf-8") as f:
            json.dump(self.state, f, indent=2, ensure_ascii=False)

    def run_cycle(self):
        """Runs a single PDCA cycle and updates the state.
        例外が発生しても絶対に停止しないようにtry/exceptで保護。
        """
        cycle_num = self.state.get("cycles_run", 0) + 1
        print(f"\n--- [AutoPDCA] Starting cycle #{cycle_num} ---")
        print("[AutoPDCA][debug] PDCA controller run_cycle invoked")
        
        try:
            self.logger.write("pdca_start", {"cycle": cycle_num})
        except Exception as e:
            print(f"[AutoPDCA] WARNING: Failed to log pdca_start: {e}")

        improvement = None
        try:
            improvement = self.pdca_controller.run_cycle(prompt="Auto self-tuning")
            print(f"[AutoPDCA] PDCA cycle completed, improvement={improvement}")
        except Exception as e:
            print(f"[AutoPDCA] ERROR in pdca_controller.run_cycle(): {e}")
            print("[AutoPDCA] Continuing with improvement=None (safe fallback)")
            try:
                self.logger.write("pdca_error", {
                    "cycle": cycle_num,
                    "error": str(e),
                    "error_type": type(e).__name__
                })
            except Exception as log_err:
                print(f"[AutoPDCA] WARNING: Failed to log error: {log_err}")
        
        try:
            self.state["cycles_run"] = cycle_num
            self.cycle_count = cycle_num
            threshold = self.score_threshold
            
            # スコアとフェーズ遷移をログに記録
            score_info = {
                "cycle": cycle_num,
                "improvement": improvement,
                "threshold": threshold,
                "has_improvement": improvement is not None and improvement > threshold
            }
            print(f"[AutoPDCA] Score info: {score_info}")
            try:
                self.logger.write("pdca_score", score_info)
            except Exception as e:
                print(f"[AutoPDCA] WARNING: Failed to log score: {e}")
            
            if improvement is not None and improvement > threshold:
                self.state["no_improvement_streak"] = 0
                print(f"[AutoPDCA] cycle #{cycle_num} -> improvement {improvement:+.3f}")
                try:
                    self.logger.write("pdca_improvement", {
                        "cycle": cycle_num,
                        "improvement": improvement,
                        "phase": "improved"
                    })
                except Exception as e:
                    print(f"[AutoPDCA] WARNING: Failed to log improvement: {e}")
            else:
                self.state["no_improvement_streak"] = self.state.get("no_improvement_streak", 0) + 1
                no_improve_count = self.state["no_improvement_streak"]
                print(f"[AutoPDCA] cycle #{cycle_num} -> no improvement, {no_improve_count}/{self.max_no_improve} threshold")
                try:
                    self.logger.write("pdca_no_improvement", {
                        "cycle": cycle_num,
                        "improvement": improvement,
                        "streak": no_improve_count,
                        "phase": "no_improvement"
                    })
                except Exception as e:
                    print(f"[AutoPDCA] WARNING: Failed to log no_improvement: {e}")
            
            self._save_state()
            self.monitor_improvement()
        except Exception as e:
            print(f"[AutoPDCA] ERROR in state update: {e}")
            print("[AutoPDCA] Attempting to save state anyway...")
            try:
                self._save_state()
            except Exception as save_err:
                print(f"[AutoPDCA] CRITICAL: Failed to save state: {save_err}")

        # レポート生成と連携処理も安全に実行
        try:
            report_dir = create_cycle_folder(
                base_path=self.report_base_path,
                cycle_id=getattr(self, "cycle_count", cycle_num),
            )
            print(f"[AutoPDCA] Report directory created: {report_dir}")
        except Exception as e:
            print(f"[AutoPDCA] ERROR: Failed to create report directory: {e}")
            report_dir = None

        # --- Flux連携 Hook ---
        if self.enable_flux_report:
            try:
                from flux_pro.dashboard_cli import generate_weekly_report  # type: ignore

                if report_dir:
                    print(f"[AutoPDCA] Triggering Flux weekly report to {report_dir} ...")
                    generate_weekly_report(auto=True, output_dir=report_dir)
                    print("[AutoPDCA] ✅ Flux weekly report generated successfully.")
                else:
                    print("[AutoPDCA] ⚠️ Skipping Flux report (no report directory)")
            except Exception as e:
                print(f"[AutoPDCA] ⚠️ Flux report skipped: {e}")
                try:
                    self.logger.write("pdca_flux_report_error", {
                        "cycle": cycle_num,
                        "error": str(e)
                    })
                except Exception:
                    pass
        else:
            print("[AutoPDCA] Flux weekly report disabled via configuration.")

        # --- Fluxダッシュボード自動更新 ---
        try:
            build_dashboard()
            print("[AutoPDCA] ✅ Dashboard auto-updated after PDCA cycle.")
            try:
                self.logger.write("pdca_dashboard_updated", {"cycle": cycle_num})
            except Exception:
                pass
        except Exception as e:
            print(f"[AutoPDCA] ⚠️ Dashboard update skipped: {e}")
            try:
                self.logger.write("pdca_dashboard_error", {
                    "cycle": cycle_num,
                    "error": str(e)
                })
            except Exception:
                pass

        # --- Stripeプラン自動同期 ---
        try:
            project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
            subprocess.run(
                ["python", "stripe_auto_loader.py", "--mode", "prod"],
                cwd=project_root,
                check=True,
                capture_output=True,
                text=True,
            )
            from no_stall_ai.utils.slack_notifier import notify_slack  # type: ignore

            notify_slack("💳 Stripe plans auto-synced (via PDCA cycle)")
            print("[AutoPDCA] ✅ Stripe plans refreshed after cycle.")
        except Exception as e:
            print(f"[AutoPDCA] ⚠️ Stripe auto-sync failed: {e}")

        # --- Slack通知 ---
        try:
            from no_stall_ai.utils.slack_notifier import notify_slack  # type: ignore

            notify_slack("✅ PDCA cycle completed — Dashboard & Reports updated successfully.")
        except Exception as e:
            print(f"[SlackNotify] ⚠️ Notification failed: {e}")

        # --- NoStall Mini 連携 ---
        try:
            from no_stall_ai.mini_no_stall import monitor_loop  # type: ignore

            monitor_loop(status="cycle_complete", source="Flux Pro")
        except Exception as e:
            print(f"[Mini NoStall] ⚠️ 呼び出し失敗: {e}")
        
        # サイクル完了をログに記録
        try:
            self.logger.write("pdca_cycle_complete", {
                "cycle": cycle_num,
                "improvement": improvement,
                "status": "completed"
            })
            print(f"[AutoPDCA] ✅ Cycle #{cycle_num} completed successfully.")
        except Exception as e:
            print(f"[AutoPDCA] WARNING: Failed to log cycle completion: {e}")

    def monitor_improvement(self):
        """Checks if the no-improvement threshold has been reached."""
        if self.state.get("no_improvement_streak", 0) >= self.max_no_improve:
            print("[AutoPDCA] Pausing due to lack of improvement.")
            self.pause()

    def pause(self):
        """Pauses the scheduled execution."""
        self.state["paused"] = True
        self._save_state()
        self.logger.write("pdca_pause", {"cycles_run": self.state["cycles_run"], "reason": "No improvement"})
        self.notifier("pdca_pause", "PDCA cycle paused due to no improvement.", self.state)
        schedule.clear()

    def resume(self):
        """Resumes the schedule if conditions are met."""
        if self.state.get("paused"):
            now = time.localtime()
            if self.resume_time and time.strftime("%H:%M", now) == self.resume_time:
                print("[AutoPDCA] Resuming scheduled cycles.")
                self.state["paused"] = False
                self.state["no_improvement_streak"] = 0
                self._save_state()
                self.logger.write("pdca_resume", {"resume_time": self.resume_time})
                self.notifier("pdca_resume", f"PDCA cycle resumed at {self.resume_time}.", self.state)
                # Re-initialize the schedule
                schedule.every(self.interval_sec).seconds.do(self.run_cycle)

    def schedule_loop(self):
        """Starts the main scheduling loop."""
        print(f"[AutoPDCA] Starting automated PDCA loop. Interval: {self.interval_sec} seconds.")
        if self.resume_time:
            print(f"[AutoPDCA] Paused cycles will resume at {self.resume_time}.")

        # Initial run
        self.run_cycle()

        schedule.every(self.interval_sec).seconds.do(self.run_cycle)
        
        # Also schedule the resume check every minute
        if self.resume_time:
            schedule.every(1).minutes.do(self.resume)

        try:
            while True:
                if not self.state.get("paused"):
                    schedule.run_pending()
                else:
                    # If paused, only check for resume condition
                    self.resume()
                time.sleep(10) # Check every 10 seconds
        except KeyboardInterrupt:
            print("\n[AutoPDCA] Automated loop stopped by user.")
            self.logger.write("pdca_stop", {"reason": "User interrupt"})

def parse_args() -> argparse.Namespace:
    """AutoPDCA の CLI 引数を解析する。"""
    parser = argparse.ArgumentParser(
        description="AutoPDCA Runner — NoStall × Flux Pro Integrated Controller"
    )
    parser.add_argument("--run", action="store_true", help="Run one PDCA cycle")
    parser.add_argument("--loop", action="store_true", help="Run multiple PDCA cycles (loop until limit)")
    parser.add_argument("--report-only", action="store_true", help="Generate only the Flux weekly report")
    parser.add_argument(
        "--config",
        type=str,
        default=str(CONFIG_PATH),
        help="Path to configuration JSON (default: no_stall_ai/configs/auto_cycle_config.json)",
    )
    return parser.parse_args()


def build_dummy_router() -> NoStallRouter:
    """Construct a dummy router for standalone CLI execution."""

    class DummyLogger:
        def __init__(self):
            self.path = "logs/pdca_dummy.log"
            self.encryption_key = "test-key"

        def write(self, event, data):
            print(f"[DummyLogger] {event}: {data}")

    def dummy_call(*args, **kwargs):
        print("[Dummy base_call] invoked")
        return {"result": "ok"}

    dummy = lambda *a, **kw: None

    class DummyContextMonitor:
        def __call__(self, *args, **kwargs):
            print("[DummyContextMonitor] invoked")
            return None

        def reset(self):
            print("[DummyContextMonitor] reset() called")

        def track(self, *args, **kwargs):
            print("[DummyContextMonitor] track() called")
            return 1.0

    router = NoStallRouter(
        base_call=dummy_call,
        scorer=DummyScorer(),
        loop_detector=DummyLoopDetector(),
        switch_policy=DummyPolicy(),
        context_monitor=DummyContextMonitor(),
        checkpoint_manager=DummyCheckpointManager(),
    )

    router.logger = DummyLogger()
    router.notifier = lambda *a, **kw: print("[Notify]", a, kw)
    return router


if __name__ == "__main__":
    args = parse_args()
    config = load_auto_config(args.config)

    if args.report_only:
        try:
            from flux_pro.dashboard_cli import generate_weekly_report  # type: ignore

            date_tag = datetime.now().strftime("%Y-%m-%d")
            report_dir = Path(config.get("report_base_path", "flux_pro/reports")) / f"{date_tag}_manual"
            report_dir.mkdir(parents=True, exist_ok=True)
            print(f"[AutoPDCA] Manual report generation to {report_dir}")
            generate_weekly_report(auto=True, output_dir=report_dir)
        except Exception as exc:
            print(f"[AutoPDCA] Manual report failed: {exc}")
        sys.exit(0)

    router = build_dummy_router()
    pdca = AutoPDCA(
        router,
        config=config,
        interval_sec=config.get("interval_sec", 1800),
        max_no_improve=config.get("loop_limit", 3),
        resume_time=config.get("resume_time"),
    )

    if args.loop:
        limit = int(config.get("loop_limit", 3))
        print(f"[AutoPDCA] Running PDCA loop up to {limit} cycles...")
        for _ in range(limit):
            pdca.run_cycle()
    elif args.run:
        print("[AutoPDCA] Running single PDCA cycle...")
        pdca.run_cycle()
    else:
        print("[AutoPDCA] No mode specified. Use --run, --loop, or --report-only.")
