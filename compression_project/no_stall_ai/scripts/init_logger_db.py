from pathlib import Path
from no_stall.mini_services.logger_mini import LoggerMini, LoggerConfig


def main() -> None:
    base_dir = Path(__file__).resolve().parents[1]  # no_stall_ai を想定
    logger = LoggerMini(LoggerConfig(base_dir=base_dir))
    print(f"[OK] logger.db 初期化完了: {base_dir / 'data' / 'logger.db'}")


if __name__ == "__main__":
    main()











