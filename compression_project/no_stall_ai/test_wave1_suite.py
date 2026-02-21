"""
test_wave1_suite.py
第1波検証バッテリー - Wave 1 Verification Suite

Self-Correct / MiniScorer / ReActPlanner の動作を検証
"""
from __future__ import annotations

import requests
import json
import time
import argparse
from typing import Dict, Any, List
from pathlib import Path
from collections import defaultdict
from datetime import datetime
import sys

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

COMMANDER_URL = "http://127.0.0.1:8200"


class Wave1TestSuite:
    """
    第1波検証バッテリー
    
    Self-Correct / MiniScorer / ReActPlanner の動作を検証
    """
    
    def __init__(self):
        self.results = {
            "self_correct": [],
            "mini_scorer": [],
            "react_planner": [],
        }
    
    def run_all_tests(self) -> Dict[str, Any]:
        """
        すべてのテストを実行
        
        Returns
        -------
        Dict[str, Any]
            テスト結果のサマリー
        """
        print("=" * 60)
        print("第1波検証バッテリー開始")
        print("=" * 60)
        
        # 1. Self-Correct テスト
        print("\n[1/3] Self-Correct テスト（壊れない度）")
        self_correct_results = self.test_self_correct()
        
        # 2. MiniScorer テスト
        print("\n[2/3] MiniScorer テスト（外さない度）")
        mini_scorer_results = self.test_mini_scorer()
        
        # 3. ReActPlanner テスト
        print("\n[3/3] ReActPlanner テスト（計画立てる度）")
        react_planner_results = self.test_react_planner()
        
        # サマリー
        summary = {
            "self_correct": self_correct_results,
            "mini_scorer": mini_scorer_results,
            "react_planner": react_planner_results,
        }
        
        self._print_summary(summary)
        
        return summary
    
    def test_self_correct(self) -> Dict[str, Any]:
        """
        Self-Correct テスト（壊れない度）
        
        Returns
        -------
        Dict[str, Any]
            テスト結果
        """
        test_cases = [
            {
                "name": "壊れたPythonコード生成",
                "task_type": "generate_code",
                "args": {
                    "language": "python",
                    "intentionally_broken": True,  # わざと壊れたコードを生成させる
                },
            },
            {
                "name": "不正なJSON生成",
                "task_type": "generate_config",
                "args": {
                    "format": "json",
                    "intentionally_broken": True,
                },
            },
            {
                "name": "不正なYAML生成",
                "task_type": "generate_config",
                "args": {
                    "format": "yaml",
                    "intentionally_broken": True,
                },
            },
            {
                "name": "不正なShellスクリプト生成",
                "task_type": "generate_script",
                "args": {
                    "language": "shell",
                    "intentionally_broken": True,
                },
            },
        ]
        
        results = []
        total_tests = len(test_cases)
        recovery_success = 0
        total_retries = 0
        
        for test_case in test_cases:
            print(f"  テスト: {test_case['name']}")
            
            request = {
                "op": "clarify",
                "intent": test_case["task_type"],
                "args": test_case["args"],
                "mode": "zero_token",
            }
            
            try:
                response = requests.post(
                    f"{COMMANDER_URL}/zero_token/loop",
                    json=request,
                    params={"max_iterations": 10},
                    timeout=60
                )
                response.raise_for_status()
                result = response.json()
                
                # Self-Check 情報を抽出
                steps = result.get("steps", [])
                self_check_info = []
                retries_count = 0
                
                for step in steps:
                    self_check = step.get("self_check", {})
                    if self_check:
                        self_check_info.append(self_check)
                        retries_count += self_check.get("retries", 0)
                
                # リカバリ成功判定
                final_status = result.get("final_status", result.get("status", "unknown"))
                recovered = final_status == "done" and any(
                    not sc.get("ok", True) for sc in self_check_info
                )
                
                if recovered:
                    recovery_success += 1
                
                total_retries += retries_count
                
                results.append({
                    "test_name": test_case["name"],
                    "final_status": final_status,
                    "recovered": recovered,
                    "retries": retries_count,
                    "self_check_count": len(self_check_info),
                })
                
                print(f"    結果: {final_status}, リトライ: {retries_count}, リカバリ: {'成功' if recovered else '失敗'}")
                
            except Exception as e:
                print(f"    エラー: {e}")
                results.append({
                    "test_name": test_case["name"],
                    "error": str(e),
                })
            
            time.sleep(1)  # API レート制限対策
        
        # 集計
        recovery_rate = (recovery_success / total_tests) * 100 if total_tests > 0 else 0.0
        avg_retries = total_retries / total_tests if total_tests > 0 else 0.0
        
        return {
            "total_tests": total_tests,
            "recovery_success": recovery_success,
            "recovery_rate": recovery_rate,
            "avg_retries": avg_retries,
            "total_retries": total_retries,
            "results": results,
        }
    
    def test_mini_scorer(self) -> Dict[str, Any]:
        """
        MiniScorer テスト（外さない度）
        
        Returns
        -------
        Dict[str, Any]
            テスト結果
        """
        test_cases = [
            {
                "name": "env系タスク（env_miniが得意）",
                "task_type": "check_env",
                "expected_mini": "env",
            },
            {
                "name": "port系タスク（port_miniが得意）",
                "task_type": "check_port",
                "expected_mini": "port",
            },
            {
                "name": "git系タスク（git_miniが得意）",
                "task_type": "git_operation",
                "expected_mini": "git",
            },
            {
                "name": "ファイル操作タスク（file_miniが得意）",
                "task_type": "file_operation",
                "expected_mini": "file",
            },
        ]
        
        results = []
        total_tests = len(test_cases)
        correct_selections = 0
        mini_switches = 0
        
        for test_case in test_cases:
            print(f"  テスト: {test_case['name']}")
            
            request = {
                "op": "clarify",
                "intent": test_case["task_type"],
                "args": {},
                "mode": "zero_token",
            }
            
            try:
                response = requests.post(
                    f"{COMMANDER_URL}/zero_token/loop",
                    json=request,
                    params={"max_iterations": 10},
                    timeout=60
                )
                response.raise_for_status()
                result = response.json()
                
                # 使用されたMiniを抽出
                steps = result.get("steps", [])
                used_minis = [step.get("mini", "unknown") for step in steps]
                
                # 最初に選ばれたMini
                first_mini = used_minis[0] if used_minis else "unknown"
                
                # Mini切り替えがあったか
                switched = len(set(used_minis)) > 1
                if switched:
                    mini_switches += 1
                
                # 期待されるMiniが選ばれたか
                expected = test_case.get("expected_mini", "")
                correct = expected.lower() in [m.lower() for m in used_minis]
                
                if correct:
                    correct_selections += 1
                
                results.append({
                    "test_name": test_case["name"],
                    "first_mini": first_mini,
                    "used_minis": used_minis,
                    "switched": switched,
                    "correct": correct,
                })
                
                print(f"    最初のMini: {first_mini}, 切り替え: {'あり' if switched else 'なし'}, 正解: {'○' if correct else '×'}")
                
            except Exception as e:
                print(f"    エラー: {e}")
                results.append({
                    "test_name": test_case["name"],
                    "error": str(e),
                })
            
            time.sleep(1)
        
        # 集計
        correct_rate = (correct_selections / total_tests) * 100 if total_tests > 0 else 0.0
        switch_rate = (mini_switches / total_tests) * 100 if total_tests > 0 else 0.0
        
        return {
            "total_tests": total_tests,
            "correct_selections": correct_selections,
            "correct_rate": correct_rate,
            "mini_switches": mini_switches,
            "switch_rate": switch_rate,
            "results": results,
        }
    
    def test_react_planner(self) -> Dict[str, Any]:
        """
        ReActPlanner テスト（計画立てる度）
        
        Returns
        -------
        Dict[str, Any]
            テスト結果
        """
        test_cases = [
            {
                "name": "envチェック→port→mini起動→検証",
                "task_type": "env_and_port_check",
                "expected_steps": 4,
            },
            {
                "name": "GitHubリポ作成→push→確認",
                "task_type": "github_repo_setup",
                "expected_steps": 3,
            },
            {
                "name": "複雑なリファクタリング",
                "task_type": "complex_refactoring",
                "expected_steps": 5,
            },
        ]
        
        results = []
        total_tests = len(test_cases)
        plan_success = 0
        total_plan_steps = 0
        dependency_resolved = 0
        
        for test_case in test_cases:
            print(f"  テスト: {test_case['name']}")
            
            request = {
                "op": "clarify",
                "intent": test_case["task_type"],
                "args": {},
                "mode": "zero_token",
            }
            
            try:
                response = requests.post(
                    f"{COMMANDER_URL}/zero_token/loop",
                    json=request,
                    params={"max_iterations": 15},
                    timeout=90
                )
                response.raise_for_status()
                result = response.json()
                
                # Plan 情報を抽出
                plan = result.get("plan", {})
                plan_steps = plan.get("steps", [])
                plan_step_count = len(plan_steps)
                
                # 実際のステップ数
                actual_steps = result.get("step_count", len(result.get("steps", [])))
                
                # 依存関係が解決されたか（簡易チェック）
                step_ids = [s.get("id") for s in plan_steps]
                dependencies = []
                for step in plan_steps:
                    deps = step.get("dependencies", [])
                    dependencies.extend(deps)
                
                # すべての依存関係がstep_idsに含まれているか
                deps_resolved = all(dep in step_ids for dep in dependencies)
                
                if deps_resolved:
                    dependency_resolved += 1
                
                # 計画が生成されたか
                if plan_step_count > 0:
                    plan_success += 1
                    total_plan_steps += plan_step_count
                
                results.append({
                    "test_name": test_case["name"],
                    "plan_steps": plan_step_count,
                    "actual_steps": actual_steps,
                    "deps_resolved": deps_resolved,
                    "plan": plan,
                })
                
                print(f"    計画ステップ数: {plan_step_count}, 実際のステップ数: {actual_steps}, 依存関係解決: {'○' if deps_resolved else '×'}")
                
            except Exception as e:
                print(f"    エラー: {e}")
                results.append({
                    "test_name": test_case["name"],
                    "error": str(e),
                })
            
            time.sleep(1)
        
        # 集計
        plan_success_rate = (plan_success / total_tests) * 100 if total_tests > 0 else 0.0
        avg_plan_steps = total_plan_steps / plan_success if plan_success > 0 else 0.0
        deps_resolution_rate = (dependency_resolved / total_tests) * 100 if total_tests > 0 else 0.0
        
        return {
            "total_tests": total_tests,
            "plan_success": plan_success,
            "plan_success_rate": plan_success_rate,
            "avg_plan_steps": avg_plan_steps,
            "dependency_resolved": dependency_resolved,
            "deps_resolution_rate": deps_resolution_rate,
            "results": results,
        }
    
    def _aggregate_results(self, all_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        複数回の検証結果を集計
        
        Parameters
        ----------
        all_results : List[Dict[str, Any]]
            全検証結果のリスト
        
        Returns
        -------
        Dict[str, Any]
            集計結果
        """
        aggregated = {
            "self_correct": {
                "total_runs": len(all_results),
                "avg_recovery_rate": 0.0,
                "avg_retries": 0.0,
                "recovery_rates": [],
                "retries_list": [],
            },
            "mini_scorer": {
                "total_runs": len(all_results),
                "avg_correct_rate": 0.0,
                "avg_switch_rate": 0.0,
                "correct_rates": [],
                "switch_rates": [],
            },
            "react_planner": {
                "total_runs": len(all_results),
                "avg_plan_success_rate": 0.0,
                "avg_plan_steps": 0.0,
                "avg_deps_resolution_rate": 0.0,
                "plan_success_rates": [],
                "plan_steps_list": [],
                "deps_resolution_rates": [],
            },
        }
        
        for result in all_results:
            # Self-Correct
            sc = result.get("self_correct", {})
            if sc:
                recovery_rate = sc.get("recovery_rate", 0.0)
                avg_retries = sc.get("avg_retries", 0.0)
                aggregated["self_correct"]["recovery_rates"].append(recovery_rate)
                aggregated["self_correct"]["retries_list"].append(avg_retries)
            
            # MiniScorer
            ms = result.get("mini_scorer", {})
            if ms:
                correct_rate = ms.get("correct_rate", 0.0)
                switch_rate = ms.get("switch_rate", 0.0)
                aggregated["mini_scorer"]["correct_rates"].append(correct_rate)
                aggregated["mini_scorer"]["switch_rates"].append(switch_rate)
            
            # ReActPlanner
            rp = result.get("react_planner", {})
            if rp:
                plan_success_rate = rp.get("plan_success_rate", 0.0)
                avg_plan_steps = rp.get("avg_plan_steps", 0.0)
                deps_resolution_rate = rp.get("deps_resolution_rate", 0.0)
                aggregated["react_planner"]["plan_success_rates"].append(plan_success_rate)
                aggregated["react_planner"]["plan_steps_list"].append(avg_plan_steps)
                aggregated["react_planner"]["deps_resolution_rates"].append(deps_resolution_rate)
        
        # 平均を計算
        if aggregated["self_correct"]["recovery_rates"]:
            aggregated["self_correct"]["avg_recovery_rate"] = sum(aggregated["self_correct"]["recovery_rates"]) / len(aggregated["self_correct"]["recovery_rates"])
            aggregated["self_correct"]["avg_retries"] = sum(aggregated["self_correct"]["retries_list"]) / len(aggregated["self_correct"]["retries_list"])
        
        if aggregated["mini_scorer"]["correct_rates"]:
            aggregated["mini_scorer"]["avg_correct_rate"] = sum(aggregated["mini_scorer"]["correct_rates"]) / len(aggregated["mini_scorer"]["correct_rates"])
            aggregated["mini_scorer"]["avg_switch_rate"] = sum(aggregated["mini_scorer"]["switch_rates"]) / len(aggregated["mini_scorer"]["switch_rates"])
        
        if aggregated["react_planner"]["plan_success_rates"]:
            aggregated["react_planner"]["avg_plan_success_rate"] = sum(aggregated["react_planner"]["plan_success_rates"]) / len(aggregated["react_planner"]["plan_success_rates"])
            aggregated["react_planner"]["avg_plan_steps"] = sum(aggregated["react_planner"]["plan_steps_list"]) / len(aggregated["react_planner"]["plan_steps_list"])
            aggregated["react_planner"]["avg_deps_resolution_rate"] = sum(aggregated["react_planner"]["deps_resolution_rates"]) / len(aggregated["react_planner"]["deps_resolution_rates"])
        
        return aggregated
    
    def _print_aggregated_summary(self, aggregated: Dict[str, Any]) -> None:
        """
        集計結果のサマリーを表示
        
        Parameters
        ----------
        aggregated : Dict[str, Any]
            集計結果
        """
        print("\n" + "=" * 60)
        print("集計結果サマリー（複数回検証の平均）")
        print("=" * 60)
        
        sc = aggregated.get("self_correct", {})
        print(f"\n[Self-Correct] 壊れない度（{sc.get('total_runs', 0)}回の平均）")
        print(f"  平均自動リカバリ成功率: {sc.get('avg_recovery_rate', 0.0):.1f}%")
        print(f"  平均リトライ回数: {sc.get('avg_retries', 0.0):.2f}")
        if sc.get("recovery_rates"):
            print(f"  成功率の範囲: {min(sc['recovery_rates']):.1f}% - {max(sc['recovery_rates']):.1f}%")
        
        ms = aggregated.get("mini_scorer", {})
        print(f"\n[MiniScorer] 外さない度（{ms.get('total_runs', 0)}回の平均）")
        print(f"  平均正しいMini選択率: {ms.get('avg_correct_rate', 0.0):.1f}%")
        print(f"  平均Mini切り替え率: {ms.get('avg_switch_rate', 0.0):.1f}%")
        if ms.get("correct_rates"):
            print(f"  選択率の範囲: {min(ms['correct_rates']):.1f}% - {max(ms['correct_rates']):.1f}%")
        
        rp = aggregated.get("react_planner", {})
        print(f"\n[ReActPlanner] 計画立てる度（{rp.get('total_runs', 0)}回の平均）")
        print(f"  平均計画生成成功率: {rp.get('avg_plan_success_rate', 0.0):.1f}%")
        print(f"  平均計画ステップ数: {rp.get('avg_plan_steps', 0.0):.2f}")
        print(f"  平均依存関係解決率: {rp.get('avg_deps_resolution_rate', 0.0):.1f}%")
        if rp.get("plan_steps_list"):
            print(f"  ステップ数の範囲: {min(rp['plan_steps_list']):.1f} - {max(rp['plan_steps_list']):.1f}")
        
        print("\n" + "=" * 60)
    
    def _print_summary(self, summary: Dict[str, Any]) -> None:
        """
        サマリーを表示
        
        Parameters
        ----------
        summary : Dict[str, Any]
            テスト結果サマリー
        """
        print("\n" + "=" * 60)
        print("第1波検証バッテリー結果サマリー")
        print("=" * 60)
        
        # Self-Correct
        sc = summary.get("self_correct", {})
        print(f"\n[Self-Correct] 壊れない度")
        print(f"  自動リカバリ成功率: {sc.get('recovery_rate', 0.0):.1f}%")
        print(f"  平均リトライ回数: {sc.get('avg_retries', 0.0):.2f}")
        
        # MiniScorer
        ms = summary.get("mini_scorer", {})
        print(f"\n[MiniScorer] 外さない度")
        print(f"  正しいMini選択率: {ms.get('correct_rate', 0.0):.1f}%")
        print(f"  Mini切り替え率: {ms.get('switch_rate', 0.0):.1f}%")
        
        # ReActPlanner
        rp = summary.get("react_planner", {})
        print(f"\n[ReActPlanner] 計画立てる度")
        print(f"  計画生成成功率: {rp.get('plan_success_rate', 0.0):.1f}%")
        print(f"  平均計画ステップ数: {rp.get('avg_plan_steps', 0.0):.2f}")
        print(f"  依存関係解決率: {rp.get('deps_resolution_rate', 0.0):.1f}%")
        
        print("\n" + "=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="第1波検証バッテリー")
    parser.add_argument(
        "--repeat",
        type=int,
        default=1,
        help="検証を繰り返す回数（デフォルト: 1）"
    )
    parser.add_argument(
        "--profile",
        type=str,
        choices=["conservative", "explore", "train", "all"],
        default=None,
        help="Routing Profile を指定（'all' で全プロファイルを比較）"
    )
    parser.add_argument(
        "--snapshot",
        action="store_true",
        help="第1波スナップショットを保存"
    )
    args = parser.parse_args()
    
    # Routing Profile の切り替え（API経由で実装する場合は後で追加）
    if args.profile and args.profile != "all":
        print(f"[設定] Routing Profile: {args.profile}")
        # TODO: Commander API 経由でプロファイルを切り替え
    
    # 繰り返し実行
    all_results = []
    for i in range(args.repeat):
        print(f"\n{'=' * 60}")
        print(f"検証実行 {i + 1}/{args.repeat}")
        print(f"{'=' * 60}")
        
        suite = Wave1TestSuite()
        results = suite.run_all_tests()
        results["run_number"] = i + 1
        results["timestamp"] = datetime.now().isoformat()
        all_results.append(results)
        
        if i < args.repeat - 1:
            print(f"\n次の検証まで5秒待機...")
            time.sleep(5)
    
    # 結果を集計
    if args.repeat > 1:
        aggregated = suite._aggregate_results(all_results)
        suite._print_aggregated_summary(aggregated)
        all_results.append({"aggregated": aggregated})
    
    # 結果をJSONファイルに保存
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = BASE / f"wave1_test_results_{timestamp}.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)
    
    print(f"\n結果を保存しました: {output_file}")
    
    # スナップショット保存
    if args.snapshot:
        snapshot_dir = BASE / "logs" / "v1_wave1_snapshot"
        snapshot_dir.mkdir(parents=True, exist_ok=True)
        
        # 各種統計を保存
        snapshot_data = {
            "timestamp": datetime.now().isoformat(),
            "test_results": all_results,
            "summary": aggregated if args.repeat > 1 else results,
        }
        
        snapshot_file = snapshot_dir / f"snapshot_{timestamp}.json"
        with open(snapshot_file, "w", encoding="utf-8") as f:
            json.dump(snapshot_data, f, ensure_ascii=False, indent=2)
        
        print(f"スナップショットを保存しました: {snapshot_file}")

