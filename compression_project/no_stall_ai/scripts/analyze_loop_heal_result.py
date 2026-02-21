"""
analyze_loop_heal_result.py
LoopHealMini結果解析スクリプト

PDCAループ結果を解析し、改善効率を可視化
"""
import sys
import json
from pathlib import Path
from typing import Dict, Any, List

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))


def analyze_pdca_result(result: Dict[str, Any]) -> Dict[str, Any]:
    """PDCAループ結果を解析"""
    analysis = {
        "overall_status": result.get("status", "unknown"),
        "iterations": result.get("iterations", 0),
        "max_iterations": result.get("max_iterations", 0),
        "execution_time_ms": result.get("execution_time_ms", 0),
        "pdca_analysis": [],
        "final_test_summary": None,
        "improvements_applied": result.get("improvements_applied", 0),
        "elo_delta": result.get("elo_delta", 0.0),
        "logs_path": result.get("logs_path")
    }
    
    # 各PDCAイテレーションを解析
    pdca_results = result.get("pdca_results", [])
    for idx, pdca_iter in enumerate(pdca_results, 1):
        iteration_analysis = {
            "iteration": idx,
            "plan": {
                "failed_tests_count": len(pdca_iter.get("plan", {}).get("failed_tests", [])),
                "failed_tests": pdca_iter.get("plan", {}).get("failed_tests", []),
                "improvement_targets": pdca_iter.get("plan", {}).get("improvement_targets", []),
                "actions_planned": pdca_iter.get("plan", {}).get("actions_planned", 0)
            },
            "do": {
                "executed_actions": pdca_iter.get("do", {}).get("executed_actions", []),
                "actions_count": len(pdca_iter.get("do", {}).get("executed_actions", [])),
                "success_rate": pdca_iter.get("do", {}).get("success_rate", 0.0)
            },
            "check": {
                "retest_summary": pdca_iter.get("check", {}).get("retest_summary", {})
            },
            "act": {
                "elo_updated": pdca_iter.get("act", {}).get("elo_updated", False),
                "registry_entries_added": pdca_iter.get("act", {}).get("registry_entries_added", 0)
            }
        }
        analysis["pdca_analysis"].append(iteration_analysis)
    
    # 最終テスト結果を解析
    final_test = result.get("final_test", {})
    if final_test:
        analysis["final_test_summary"] = {
            "overall_status": final_test.get("overall_status", "unknown"),
            "success_rate": final_test.get("success_rate", 0.0),
            "total_tests": final_test.get("total_tests", 0),
            "passed": final_test.get("passed", 0),
            "failed": final_test.get("failed", 0)
        }
    
    return analysis


def print_analysis_report(analysis: Dict[str, Any]):
    """解析結果を可読形式で出力"""
    print("\n" + "=" * 70)
    print("LoopHealMini PDCAループ解析レポート")
    print("=" * 70)
    
    # 全体サマリー
    print(f"\n【全体サマリー】")
    print(f"  ステータス: {analysis['overall_status']}")
    print(f"  実行イテレーション: {analysis['iterations']} / {analysis['max_iterations']}")
    print(f"  実行時間: {analysis['execution_time_ms']:.2f}ms ({analysis['execution_time_ms']/1000:.2f}秒)")
    print(f"  改善適用数: {analysis['improvements_applied']}")
    print(f"  ELO変化: {analysis['elo_delta']:+.2f}")
    if analysis['logs_path']:
        print(f"  ログパス: {analysis['logs_path']}")
    
    # 各PDCAイテレーション
    print(f"\n【PDCAイテレーション詳細】")
    for iter_analysis in analysis["pdca_analysis"]:
        print(f"\n--- イテレーション {iter_analysis['iteration']} ---")
        
        plan = iter_analysis["plan"]
        print(f"  [Plan]")
        print(f"    失敗テスト数: {plan['failed_tests_count']}")
        if plan["failed_tests"]:
            print(f"    失敗テスト: {', '.join(plan['failed_tests'][:3])}" + 
                  (f" (+{len(plan['failed_tests'])-3}件)" if len(plan['failed_tests']) > 3 else ""))
        if plan["improvement_targets"]:
            print(f"    改善対象: {', '.join(plan['improvement_targets'])}")
        print(f"    計画アクション数: {plan['actions_planned']}")
        
        do = iter_analysis["do"]
        print(f"  [Do]")
        print(f"    実行アクション数: {do['actions_count']}")
        if do["executed_actions"]:
            print(f"    実行アクション: {', '.join(do['executed_actions'][:3])}" +
                  (f" (+{len(do['executed_actions'])-3}件)" if len(do['executed_actions']) > 3 else ""))
        print(f"    成功率: {do['success_rate']*100:.1f}%")
        
        check = iter_analysis["check"]["retest_summary"]
        print(f"  [Check]")
        if check.get("total", 0) > 0:
            print(f"    再テスト結果: {check.get('passed', 0)}/{check.get('total', 0)} 成功")
            if check.get("success_rate"):
                print(f"    成功率: {check.get('success_rate', 0)*100:.1f}%")
        else:
            print(f"    再テスト結果: データなし")
        
        act = iter_analysis["act"]
        print(f"  [Act]")
        print(f"    ELO更新: {'✓' if act['elo_updated'] else '✗'}")
        print(f"    Pattern Registry登録: {act['registry_entries_added']}件")
    
    # 最終テスト結果
    if analysis["final_test_summary"]:
        final = analysis["final_test_summary"]
        print(f"\n【最終テスト結果】")
        print(f"  ステータス: {final['overall_status']}")
        print(f"  成功率: {final['success_rate']*100:.1f}%")
        print(f"  テスト数: {final['total_tests']} ({final['passed']}成功, {final['failed']}失敗)")
    
    # 改善効率評価
    print(f"\n【改善効率評価】")
    if analysis["final_test_summary"]:
        success_rate = analysis["final_test_summary"]["success_rate"]
        if success_rate >= 0.95:
            efficiency = "優秀 (Excellent)"
        elif success_rate >= 0.85:
            efficiency = "良好 (Good)"
        elif success_rate >= 0.70:
            efficiency = "普通 (Average)"
        else:
            efficiency = "要改善 (Needs Improvement)"
        print(f"  総合評価: {efficiency}")
    
    if analysis["improvements_applied"] > 0:
        print(f"  改善適用: ✓ {analysis['improvements_applied']}回")
    else:
        print(f"  改善適用: - (改善不要または改善失敗)")
    
    if analysis["elo_delta"] > 0:
        print(f"  ELO向上: +{analysis['elo_delta']:.2f} (学習効果あり)")
    elif analysis["elo_delta"] == 0:
        print(f"  ELO変化: ±0 (学習効果なし)")
    else:
        print(f"  ELO変化: {analysis['elo_delta']:.2f} (要確認)")
    
    print("\n" + "=" * 70)


def main():
    """メイン関数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="LoopHealMini結果解析スクリプト")
    parser.add_argument("json_file", nargs="?", help="解析するJSONファイルパス（省略時は標準入力から読み込み）")
    parser.add_argument("--log", action="store_true", help="最新のログファイルを自動検出")
    
    args = parser.parse_args()
    
    # JSONデータを読み込み
    if args.log:
        # 最新のログファイルを検出
        log_dir = BASE / "logs" / "factory_tests"
        if log_dir.exists():
            loop_heal_logs = sorted(log_dir.glob("loop_heal_*.json"), reverse=True)
            if loop_heal_logs:
                json_file = loop_heal_logs[0]
                print(f"最新のログファイルを検出: {json_file}")
            else:
                print("❌ loop_heal_*.json が見つかりません")
                return 1
        else:
            print("❌ ログディレクトリが見つかりません")
            return 1
    elif args.json_file:
        json_file = Path(args.json_file)
    else:
        # 標準入力から読み込み
        try:
            data = json.load(sys.stdin)
        except json.JSONDecodeError as e:
            print(f"❌ JSON解析エラー: {e}")
            return 1
        else:
            analysis = analyze_pdca_result(data)
            print_analysis_report(analysis)
            return 0
    
    # ファイルから読み込み
    if not json_file.exists():
        print(f"❌ ファイルが見つかりません: {json_file}")
        return 1
    
    try:
        with open(json_file, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        print(f"❌ JSON解析エラー: {e}")
        return 1
    except Exception as e:
        print(f"❌ ファイル読み込みエラー: {e}")
        return 1
    
    # 解析とレポート出力
    analysis = analyze_pdca_result(data)
    print_analysis_report(analysis)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())



