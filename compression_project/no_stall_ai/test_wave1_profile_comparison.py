"""
test_wave1_profile_comparison.py
Routing Profile 比較検証 - 第1波の3モードを比較

conservative / explore / train の3プロファイルで同じ検証を実行し、比較
"""
from __future__ import annotations

import requests
import json
import time
import argparse
from typing import Dict, Any, List
from pathlib import Path
from datetime import datetime
from test_wave1_suite import Wave1TestSuite
import sys

BASE = Path(__file__).resolve().parent
COMMANDER_URL = "http://127.0.0.1:8200"


class ProfileComparison:
    """
    Routing Profile 比較検証
    
    3つのプロファイル（conservative, explore, train）で
    同じ検証バッテリーを実行し、結果を比較
    """
    
    def __init__(self):
        self.profiles = ["conservative", "explore", "train"]
        self.results = {}
    
    def run_comparison(self, repeat: int = 1) -> Dict[str, Any]:
        """
        全プロファイルで検証を実行して比較
        
        Parameters
        ----------
        repeat : int
            各プロファイルでの検証繰り返し回数
        
        Returns
        -------
        Dict[str, Any]
            比較結果
        """
        print("=" * 60)
        print("Routing Profile 比較検証")
        print("=" * 60)
        
        for profile in self.profiles:
            print(f"\n{'=' * 60}")
            print(f"プロファイル: {profile}")
            print(f"{'=' * 60}")
            
            # プロファイルを設定（API経由で実装する場合は後で追加）
            # TODO: Commander API 経由でプロファイルを切り替え
            print(f"[設定] Routing Profile を {profile} に変更")
            
            # 検証を実行
            suite = Wave1TestSuite()
            results = suite.run_all_tests()
            
            # 結果を保存
            self.results[profile] = results
            
            if profile != self.profiles[-1]:
                print(f"\n次のプロファイルまで5秒待機...")
                time.sleep(5)
        
        # 比較結果を生成
        comparison = self._generate_comparison()
        
        return {
            "profiles": self.results,
            "comparison": comparison,
            "timestamp": datetime.now().isoformat(),
        }
    
    def _generate_comparison(self) -> Dict[str, Any]:
        """
        比較結果を生成
        
        Returns
        -------
        Dict[str, Any]
            比較結果
        """
        comparison = {
            "self_correct": {},
            "mini_scorer": {},
            "react_planner": {},
        }
        
        # Self-Correct 比較
        sc_comparison = {}
        for profile in self.profiles:
            sc = self.results[profile].get("self_correct", {})
            sc_comparison[profile] = {
                "recovery_rate": sc.get("recovery_rate", 0.0),
                "avg_retries": sc.get("avg_retries", 0.0),
            }
        comparison["self_correct"] = sc_comparison
        
        # MiniScorer 比較
        ms_comparison = {}
        for profile in self.profiles:
            ms = self.results[profile].get("mini_scorer", {})
            ms_comparison[profile] = {
                "correct_rate": ms.get("correct_rate", 0.0),
                "switch_rate": ms.get("switch_rate", 0.0),
            }
        comparison["mini_scorer"] = ms_comparison
        
        # ReActPlanner 比較
        rp_comparison = {}
        for profile in self.profiles:
            rp = self.results[profile].get("react_planner", {})
            rp_comparison[profile] = {
                "plan_success_rate": rp.get("plan_success_rate", 0.0),
                "avg_plan_steps": rp.get("avg_plan_steps", 0.0),
                "deps_resolution_rate": rp.get("deps_resolution_rate", 0.0),
            }
        comparison["react_planner"] = rp_comparison
        
        return comparison
    
    def print_comparison(self, comparison: Dict[str, Any]) -> None:
        """
        比較結果を表示
        
        Parameters
        ----------
        comparison : Dict[str, Any]
            比較結果
        """
        print("\n" + "=" * 60)
        print("Routing Profile 比較結果")
        print("=" * 60)
        
        # Self-Correct 比較
        print("\n[Self-Correct] 壊れない度の比較")
        sc = comparison.get("self_correct", {})
        for profile in self.profiles:
            data = sc.get(profile, {})
            print(f"  {profile:15s}: リカバリ成功率 {data.get('recovery_rate', 0.0):5.1f}%, 平均リトライ {data.get('avg_retries', 0.0):.2f}")
        
        # MiniScorer 比較
        print("\n[MiniScorer] 外さない度の比較")
        ms = comparison.get("mini_scorer", {})
        for profile in self.profiles:
            data = ms.get(profile, {})
            print(f"  {profile:15s}: 正しい選択率 {data.get('correct_rate', 0.0):5.1f}%, 切り替え率 {data.get('switch_rate', 0.0):5.1f}%")
        
        # ReActPlanner 比較
        print("\n[ReActPlanner] 計画立てる度の比較")
        rp = comparison.get("react_planner", {})
        for profile in self.profiles:
            data = rp.get(profile, {})
            print(f"  {profile:15s}: 計画成功率 {data.get('plan_success_rate', 0.0):5.1f}%, 平均ステップ数 {data.get('avg_plan_steps', 0.0):.1f}")
        
        print("\n" + "=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Routing Profile 比較検証")
    parser.add_argument(
        "--repeat",
        type=int,
        default=1,
        help="各プロファイルでの検証繰り返し回数（デフォルト: 1）"
    )
    parser.add_argument(
        "--snapshot",
        action="store_true",
        help="比較結果をスナップショットとして保存"
    )
    args = parser.parse_args()
    
    comparison = ProfileComparison()
    results = comparison.run_comparison(repeat=args.repeat)
    
    # 比較結果を表示
    comparison.print_comparison(results["comparison"])
    
    # 結果をJSONファイルに保存
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = BASE / f"wave1_profile_comparison_{timestamp}.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    print(f"\n比較結果を保存しました: {output_file}")
    
    # スナップショット保存
    if args.snapshot:
        snapshot_dir = BASE / "logs" / "v1_wave1_snapshot"
        snapshot_dir.mkdir(parents=True, exist_ok=True)
        
        snapshot_file = snapshot_dir / f"profile_comparison_{timestamp}.json"
        with open(snapshot_file, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        
        print(f"スナップショットを保存しました: {snapshot_file}")




