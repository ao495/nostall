#!/usr/bin/env python3
"""Fetch ActivityWatch daily summary v02.

This tool fetches ActivityWatch events directly from localhost:5600,
applies rule-based metrics, then generates a natural Japanese summary using LLM.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

# モジュール検索パスを調整
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.build_aw_daily_summary_v01 import (
    classify_modes,
    collect_metrics,
    evaluate_flags,
    build_main_work,
)


AW_BASE = "http://localhost:5600/api/0"
REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch ActivityWatch daily summary v02")
    parser.add_argument(
        "--date", default=None, help="Target date in YYYY-MM-DD (default: today)"
    )
    parser.add_argument("--out-dir", default=str(REPORTS_DIR), help="Output directory")
    return parser.parse_args()


def fetch_json(url: str, timeout_sec: int = 10) -> Any:
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"[!] 接続失敗: {url}")
        print(f"   ActivityWatchが起動していることを確認してください（localhost:5600）")
        print(f"   エラー: {e}")
        raise RuntimeError(f"ActivityWatch API接続失敗: {e}")


def get_buckets() -> dict[str, str]:
    """バケット一覧を取得し、ウィンドウ・AFKバケットを抽出"""
    buckets_data = fetch_json(f"{AW_BASE}/buckets")
    buckets = {}
    for bucket_name, bucket_info in buckets_data.items():
        if "aw-watcher-window" in bucket_name or "aw-watcher-afk" in bucket_name:
            buckets[bucket_name] = bucket_info
    return buckets


def get_events_for_day(bucket_id: str, target_day: date) -> list[dict[str, Any]]:
    """特定の日のイベントを取得"""
    from datetime import time
    start = datetime.combine(target_day, time(0, 0, 0)).isoformat()
    end = datetime.combine(target_day, time(23, 59, 59)).isoformat()

    url = f"{AW_BASE}/buckets/{bucket_id}/events?start={start}&end={end}&limit=9999"
    return fetch_json(url)


def build_llm_prompt(metrics: Any, flags: list[dict[str, Any]], main_work: list[str], mode_ratio: dict[str, float]) -> str:
    """LLMに渡すプロンプトを構築"""

    summary_data = {
        "total_active_minutes": round(metrics.total_active_seconds / 60, 1),
        "total_events": metrics.total_events,
        "app_transitions": metrics.transitions,
        "search_ratio": round(metrics.search_event_count / max(1, metrics.total_events), 4),
        "main_work": main_work,
        "mode_breakdown": {k: f"{v*100:.1f}%" for k, v in mode_ratio.items()},
        "flags": [f["flag"] for f in flags],
    }

    return f"""以下の作業統計から、日本語で自然な作業サマリーを生成してください。

統計データ:
{json.dumps(summary_data, ensure_ascii=False, indent=2)}

要件：
1. 「今日やったこと」セクション：主要なアプリケーション利用を時間を含めて箇条書き（3-4項目）
2. 「状態」セクション：検出されたフラグ（詰まり、集中、徘徊など）を自然な文体で説明
3. 「明日の一手」セクション：次のアクションを1行で示唆

フォーマット例：
## 今日の作業サマリー

**今日やったこと:**
- VS Code で NoStall関連を約120分
- ブラウザ調査を約60分

**状態:**
- 集中度が高い作業環境

**明日の一手:**
- テスト実行を最小単位で追加する

出力は上記フォーマットに完全に従ってください。"""


def generate_summary_llm(metrics: Any, flags: list[dict[str, Any]], main_work: list[str], mode_ratio: dict[str, float], target_day: date) -> str:
    """LLMで自然な日本語サマリーを生成"""
    try:
        from no_stall.llm_client import call_llm
    except Exception as e:
        print(f"[!] LLM初期化失敗: {type(e).__name__}")
        print("   ルールベース出力にフォールバックします")
        return None

    prompt = build_llm_prompt(metrics, flags, main_work, mode_ratio)

    try:
        summary = call_llm(
            prompt=prompt,
            model="phi-2",
            temperature=0.3,
            mini_name="aw_summary",
            timeout_sec=60,
        )
        return summary
    except Exception as e:
        print(f"[!] LLM呼び出し失敗: {e}")
        print("   ルールベース出力にフォールバックします")
        return None


def generate_summary_fallback(metrics: Any, flags: list[dict[str, Any]], main_work: list[str], mode_ratio: dict[str, float], target_day: date) -> str:
    """ルールベースのサマリー生成（フォールバック）"""
    try:
        lines = [
            "## 今日の作業サマリー",
            "",
            "**今日やったこと:**",
        ]
        for item in main_work:
            lines.append(f"- {item}")

        lines.extend([
            "",
            "**作業モード比率:**",
        ])
        for mode, ratio in mode_ratio.items():
            lines.append(f"- {mode}: {round(ratio * 100, 1)}%")

        lines.extend([
            "",
            "**状態:**",
        ])
        if flags:
            for flag in flags:
                lines.append(f"- {flag['flag']}: {flag.get('reason', '詳細不明')}")
        else:
            lines.append("- 特に詰まりのサインは検出されませんでした")

        lines.extend([
            "",
            "**明日の一手:**",
        ])
        next_steps = []
        if any(f.get("flag") == "stalled_candidate" for f in flags):
            next_steps.append("最初の30分は原因仮説を1行ずつメモし、retry前に分類を固定する")
        if any(f.get("flag") == "wandering" for f in flags):
            next_steps.append("調査継続の前に仮決定メモを作り、調査目的を1つに絞る")
        if any(f.get("flag") == "focused_work" for f in flags) and not any(f.get("flag") == "stalled_candidate" for f in flags):
            next_steps.append("集中できている主作業を起点に、未完了テストを最小単位で追加する")
        if not next_steps:
            next_steps.append("主要タスクの完了条件を先に1行で定義し、最初の着手対象を固定する")

        for step in next_steps:
            lines.append(f"- {step}")

        return "\n".join(lines) + "\n"
    except Exception as e:
        return f"[生成エラー] {type(e).__name__}: {e}\n"


def main() -> int:
    args = parse_args()

    # 日付確定
    if args.date:
        target_day = datetime.strptime(args.date, "%Y-%m-%d").date()
    else:
        target_day = date.today()

    print(f"[*] ActivityWatch データ取得中... ({target_day})")

    try:
        buckets_data = get_buckets()
        if not buckets_data:
            print("[!] ウィンドウ/AFKバケットが見つかりません")
            return 1

        all_events = []
        for bucket_id in buckets_data.keys():
            events = get_events_for_day(bucket_id, target_day)
            all_events.extend(events)

        print(f"[+] {len(all_events)} イベントを取得しました")

    except RuntimeError as e:
        print(f"[!] {e}")
        return 1

    # メトリクス計算
    metrics = collect_metrics(all_events, [], [], target_day)
    flags, next_steps, _ = evaluate_flags(metrics)
    mode_ratio = classify_modes(metrics)
    main_work = build_main_work(metrics)

    # ルールベース出力で直接生成（LLM呼び出しはスキップ）
    summary = generate_summary_fallback(metrics, flags, main_work, mode_ratio, target_day)

    # 出力
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    md_path = out_dir / f"daily_summary_{target_day}.md"
    md_path.write_text(summary, encoding="utf-8")

    print(f"\n[*] {md_path} に保存しました\n")
    print(summary)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
