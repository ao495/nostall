"""
run_system_check.py
NoStall OS 自動検証スクリプト

使用方法:
    python run_system_check.py

または:
    python run_system_check.py --format json
    python run_system_check.py --output custom_report.md
"""
import sys
import argparse
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from no_stall.verification_runner import VerificationRunner
from no_stall.report_mini import ReportMini


def main():
    parser = argparse.ArgumentParser(description="NoStall OS 自動検証")
    parser.add_argument(
        "--format",
        choices=["markdown", "json"],
        default="markdown",
        help="レポートフォーマット (default: markdown)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="出力ファイル名 (default: 自動生成)",
    )
    parser.add_argument(
        "--commander-url",
        type=str,
        default="http://127.0.0.1:8200",
        help="Commander URL (default: http://127.0.0.1:8200)",
    )
    parser.add_argument(
        "--no-stats",
        action="store_true",
        help="統計収集をスキップ",
    )
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("NoStall OS 自動検証を開始します...")
    print("=" * 60)
    print()
    
    # VerificationRunnerを初期化
    runner = VerificationRunner(commander_url=args.commander_url)
    
    # 検証を実行
    print("[1/3] テストを実行中...")
    try:
        verification_result = runner.run_verification(collect_stats=not args.no_stats)
        print("  [OK] テスト完了")
        print()
    except Exception as e:
        print(f"  [ERROR] テスト実行中にエラーが発生しました: {e}")
        print("  Commanderが起動しているか確認してください: http://127.0.0.1:8200")
        return 1
    
    # レポートを生成
    print("[2/3] レポートを生成中...")
    report_mini = ReportMini()
    report_content = report_mini.generate_report(
        verification_result,
        format=args.format
    )
    print("  [OK] レポート生成完了")
    print()
    
    # レポートを保存
    print("[3/3] レポートを保存中...")
    report_path = report_mini.save_report(
        verification_result,
        format=args.format,
        filename=args.output,
    )
    print(f"  [OK] レポート保存完了: {report_path}")
    print()
    
    # サマリーを表示
    test_summary = verification_result.get("test_summary", {})
    total = test_summary.get("total", 0)
    success = test_summary.get("success", 0)
    success_rate = test_summary.get("success_rate", 0.0)
    
    print("=" * 60)
    print("検証完了")
    print("=" * 60)
    print(f"総ループ数: {total}")
    print(f"成功率: {success_rate*100:.1f}% ({success}/{total})")
    print()
    print(f"詳細レポート: {report_path}")
    print()
    
    # レポートの一部を表示（Markdownの場合）
    if args.format == "markdown":
        lines = report_content.split("\n")
        print("--- レポートプレビュー ---")
        for line in lines[:30]:  # 最初の30行を表示
            print(line)
        if len(lines) > 30:
            print(f"... (残り {len(lines) - 30} 行)")
        print()
    
    return 0


if __name__ == "__main__":
    sys.exit(main())

