#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
NoStall Ecosystem Auto-Checker
全サービスを自動起動し、健康状態をチェックする
"""
import sys
import time
from pathlib import Path

# プロジェクトルートをパスに追加
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.auto_launch import launch_all_services
from modules.port_check import wait_for_ports
from modules.api_check import run_api_tests
from modules.health_score import compute_score
from modules.reporter import save_report

REQUIRED_PORTS = {
    "hub": 8100,
    "commander": 8200,
    "clarify": 8101,
    "projectmap": 8302,
}


def main():
    print("=" * 60)
    print("NoStall Ecosystem Auto-Check Starting")
    print("=" * 60)
    print()

    # 1. 全サービス起動
    print("=== Step 1: Launching all services ===")
    launch_all_services()

    # 2. ポート待機
    print("\n=== Step 2: Waiting for services to become healthy ===")
    wait_for_ports(REQUIRED_PORTS)

    # 3. APIテスト
    print("\n=== Step 3: Running ecosystem API tests ===")
    results = run_api_tests()

    # 4. スコア計算
    print("\n=== Step 4: Computing health score ===")
    score = compute_score(results)

    # 5. レポート保存
    print("\n=== Step 5: Saving report ===")
    save_report(results, score)

    print("\n" + "=" * 60)
    print("[SUCCESS] DONE")
    print("=" * 60)
    print(f"Health Score: {score}/100")
    print(f"Report saved → ecosystem_checker/reports/health_report.md")
    print(f"JSON saved → ecosystem_checker/reports/health_report.json")
    print()


if __name__ == "__main__":
    main()

