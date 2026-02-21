"""
controller.py
NoStall DevCycle v2.0: フェーズを順番に実行し、
--auto-cycle 指定で自己進化ループが働きます。

注意: interview_agent.py, review_agent.py, finalize_agent.py は廃止されました。
現在は nostall_core の関数を使用して異常検知と学習を行います。
"""

import argparse
import json
import os
from utils import log_event, nostall_recovery, record_metrics, _log_file_path
import nostall_core  # detect_anomaly, recovery_hint, apply_learning

def execute_cycle(verbose: bool = False) -> bool:
    """
    1サイクル分を実行。
    成否（エラーありなし）をブール値で返します。
    
    注意: 旧実装の interview_agent.py, review_agent.py, finalize_agent.py は
    廃止されました。現在はログ分析による異常検知のみを行います。
    """
    try:
        log_event("[controller] Cycle execution started (legacy agent scripts removed)")
        # 旧実装のフェーズ実行は削除されました
        # 現在はログ分析による異常検知のみを実行
        return True
    except Exception as e:
        log_event(f"[controller] サイクル内エラー: {e}")
        nostall_recovery()
        return False

def main() -> None:
    parser = argparse.ArgumentParser(description="NoStall DevCycle controller")
    parser.add_argument("--verbose", action="store_true", help="詳細ログをコンソールに表示")
    parser.add_argument("--auto-cycle", action="store_true", help="自己進化ループを有効にする")
    parser.add_argument("--loops", type=int, default=3, help="自己進化ループの実行回数（デフォルト3）")
    args = parser.parse_args()

    # VERBOSE 環境変数設定
    if args.verbose:
        os.environ["VERBOSE"] = "1"

    if not args.auto_cycle:
        # 単一サイクル実行
        log_event("[controller] DevCycle 開始")
        success = execute_cycle(verbose=args.verbose)
        if success:
            log_event("[controller] DevCycle 全フェーズ完了")
        else:
            log_event("[controller] DevCycle 異常終了")
        return

    # Self-Evolving Cycle
    loop_summary_path = "reports/loop_summary.jsonl"
    os.makedirs("reports", exist_ok=True)
    log_event(f"[controller] Self-Evolving Cycle 開始 (loops={args.loops})")

    for i in range(1, args.loops + 1):
        log_event(f"[controller] ---- Loop {i} 開始 ----")
        success = execute_cycle(verbose=args.verbose)

        # 異常検知（nostall_core の関数を使用）
        try:
            log_file = str(_log_file_path())
            tag = nostall_core.detect_anomaly(log_file)
            hint = nostall_core.recovery_hint(tag)
            nostall_core.apply_learning({
                "success": success and tag == "clean",
                "details": {"loop": i, "tag": tag}
            })
        except Exception as e:
            log_event(f"[controller] WARNING: Anomaly detection failed: {e}")
            tag = "unknown"
            hint = "Unable to detect anomalies due to error"

        # メトリクス計算（例: 成功率のみ記録。圧縮率・再送率は未実装）
        metrics = {
            "loop": i,
            "error_tag": tag,
            "success": success and tag == "clean"
        }
        try:
            record_metrics(metrics)
        except Exception as e:
            log_event(f"[controller] WARNING: Failed to record metrics: {e}")

        # ループ概要をレポートに追記
        try:
            with open(loop_summary_path, "a", encoding="utf-8") as f:
                json.dump({"loop": i, "tag": tag, "hint": hint, "metrics": metrics}, f, ensure_ascii=False)
                f.write("\n")
        except Exception as e:
            log_event(f"[controller] WARNING: Failed to write loop summary: {e}")
        
        log_event(f"[controller] Loop {i} 終了 tag={tag}, hint={hint}")

    log_event("[controller] 全Self-Evolving Cycle終了")

if __name__ == "__main__":
    main()
