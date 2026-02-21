from pathlib import Path
from no_stall.mini_services.logger_mini import LoggerMini, LoggerConfig


def main() -> None:
    base_dir = Path(__file__).resolve().parents[1]  # no_stall_ai
    logger = LoggerMini(LoggerConfig(base_dir=base_dir))

    print("=== LoggerMini テスト開始 ===")

    logger.log_command("python -V", cwd=str(base_dir), exit_code=0, shell="powershell")
    logger.log_error("テストエラーです", {"info": "just a test"}, source="test_logger")
    logger.log_navigation(str(base_dir / "no_stall"), reason="cd test")
    logger.log_mini_usage("mini_test_001", "test_task", status="ok", latency_ms=45.6)

    summary = logger.get_summary_today()
    print("Today summary:", summary)
    print("=== LoggerMini テスト完了 ===")


if __name__ == "__main__":
    main()











