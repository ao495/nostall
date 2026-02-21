"""
router_self_diagnostic.py
Router自己分析可視化ツール（Self-Diagnostic AI Router）

Router自身が自分の判断を振り返り、学習する仕組みを可視化するCLIツール
- 選択したMiniの結果がエラーなら → -score
- Fallbackが発生したら → 自己評価記録
- 連続成功なら → 信頼度UP
- ELO・synergy の予測誤差も記録
"""

import sys
import os
import requests
from pathlib import Path
from typing import Dict, List, Optional
from collections import defaultdict

# WindowsでUTF-8出力を有効化
if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8')
        if hasattr(sys.stderr, 'reconfigure'):
            sys.stderr.reconfigure(encoding='utf-8')
        os.environ['PYTHONIOENCODING'] = 'utf-8'
    except Exception:
        pass

# プロジェクトルートをパスに追加
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

HUB_URL = "http://127.0.0.1:8100"


def format_percentage(value: float) -> str:
    """パーセンテージをフォーマット"""
    return f"{value:.1%}"


def display_diagnostic_summary(data: Dict):
    """診断サマリーを表示"""
    print("\n" + "=" * 100)
    print("🔍 Router自己分析（Self-Diagnostic AI Router）")
    print("=" * 100)
    print()
    
    total_decisions = data.get("total_decisions", 0)
    success_rate = data.get("success_rate", 0.0)
    error_rate = data.get("error_rate", 0.0)
    decision_accuracy = data.get("decision_accuracy", {})
    accuracy_rate = decision_accuracy.get("accuracy_rate", 0.0)
    
    print("【全体統計】")
    print(f"  総判断回数: {total_decisions}回")
    print(f"  成功率: {format_percentage(success_rate)}")
    print(f"  エラー率: {format_percentage(error_rate)}")
    print(f"  判断精度: {format_percentage(accuracy_rate)}")
    print()


def display_operation_stats(data: Dict):
    """Operation別統計を表示"""
    operation_stats = data.get("operation_stats", {})
    
    if not operation_stats:
        return
    
    print("【Operation別統計】")
    print("-" * 100)
    
    # 総実行回数でソート
    sorted_operations = sorted(
        operation_stats.items(),
        key=lambda x: x[1]["total"],
        reverse=True
    )
    
    for operation, stats in sorted_operations:
        total = stats["total"]
        success = stats["success"]
        error = stats["error"]
        success_rate = success / total if total > 0 else 0.0
        
        print(f"  {operation}")
        print(f"    総実行回数: {total}回")
        print(f"    成功率: {format_percentage(success_rate)} ({success}/{total})")
        print(f"    エラー率: {format_percentage(error / total if total > 0 else 0.0)} ({error}/{total})")
        print()


def display_mini_selection_stats(data: Dict):
    """Mini選択統計を表示"""
    mini_selection_stats = data.get("mini_selection_stats", {})
    
    if not mini_selection_stats:
        return
    
    print("【Mini選択統計（上位10位）】")
    print("-" * 100)
    
    # 選択回数でソート
    sorted_minis = sorted(
        mini_selection_stats.items(),
        key=lambda x: x[1]["selected"],
        reverse=True
    )
    
    for i, (mini_id, stats) in enumerate(sorted_minis[:10], 1):
        selected = stats["selected"]
        success = stats["success"]
        error = stats["error"]
        success_rate = success / selected if selected > 0 else 0.0
        
        print(f"  {i}. {mini_id[:50]:<50}")
        print(f"     選択回数: {selected}回")
        print(f"     成功率: {format_percentage(success_rate)} ({success}/{selected})")
        print(f"     エラー率: {format_percentage(error / selected if selected > 0 else 0.0)} ({error}/{selected})")
        print()


def display_decision_accuracy(data: Dict):
    """判断精度の詳細を表示"""
    decision_accuracy = data.get("decision_accuracy", {})
    
    if not decision_accuracy:
        return
    
    total_with_candidates = decision_accuracy.get("total_with_candidates", 0)
    correct_selections = decision_accuracy.get("correct_selections", 0)
    incorrect_selections = decision_accuracy.get("incorrect_selections", 0)
    accuracy_rate = decision_accuracy.get("accuracy_rate", 0.0)
    
    if total_with_candidates == 0:
        return
    
    print("【判断精度分析】")
    print("-" * 100)
    print(f"  候補が複数あった判断: {total_with_candidates}回")
    print(f"  最適なMiniを選択: {correct_selections}回")
    print(f"  最適でないMiniを選択: {incorrect_selections}回")
    print(f"  判断精度: {format_percentage(accuracy_rate)}")
    print()
    
    # 判断精度の評価
    if accuracy_rate >= 0.8:
        print("  ✅ Routerの判断精度は非常に高いです")
    elif accuracy_rate >= 0.6:
        print("  ⚠️  Routerの判断精度は中程度です。改善の余地があります")
    else:
        print("  ❌ Routerの判断精度が低いです。学習が必要です")
    print()


def display_recommendations(data: Dict):
    """改善推奨を表示"""
    print("【改善推奨】")
    print("-" * 100)
    
    success_rate = data.get("success_rate", 0.0)
    error_rate = data.get("error_rate", 0.0)
    decision_accuracy = data.get("decision_accuracy", {})
    accuracy_rate = decision_accuracy.get("accuracy_rate", 0.0)
    
    recommendations = []
    
    if success_rate < 0.7:
        recommendations.append("成功率が低いです。Miniの選択基準を見直してください")
    
    if error_rate > 0.3:
        recommendations.append("エラー率が高いです。エラーが発生しやすいMiniを避けるように学習してください")
    
    if accuracy_rate < 0.6:
        recommendations.append("判断精度が低いです。ELOレートや相性スコアの重み付けを調整してください")
    
    operation_stats = data.get("operation_stats", {})
    for operation, stats in operation_stats.items():
        op_success_rate = stats["success"] / stats["total"] if stats["total"] > 0 else 0.0
        if op_success_rate < 0.5:
            recommendations.append(f"{operation}操作の成功率が低いです。専用のMiniを検討してください")
    
    if recommendations:
        for i, rec in enumerate(recommendations, 1):
            print(f"  {i}. {rec}")
    else:
        print("  ✅ 特に改善が必要な項目はありません")
    
    print()


def main():
    """メイン処理"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Router自己分析可視化ツール")
    parser.add_argument(
        "--window-hours",
        type=int,
        default=24,
        help="集計対象の時間ウィンドウ（時間、デフォルト: 24時間）"
    )
    parser.add_argument(
        "--view",
        type=str,
        choices=["summary", "detailed", "recommendations"],
        default="summary",
        help="表示形式（summary: サマリー, detailed: 詳細, recommendations: 推奨）"
    )
    
    args = parser.parse_args()
    
    window_seconds = args.window_hours * 3600
    
    try:
        # APIから診断データを取得
        params = {
            "window_seconds": window_seconds,
        }
        
        response = requests.get(f"{HUB_URL}/api/router/diagnostic", params=params, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            
            if "error" in data:
                print(f"❌ エラー: {data['error']}")
                return
            
            if args.view == "summary":
                display_diagnostic_summary(data)
            elif args.view == "detailed":
                display_diagnostic_summary(data)
                display_operation_stats(data)
                display_mini_selection_stats(data)
                display_decision_accuracy(data)
            elif args.view == "recommendations":
                display_diagnostic_summary(data)
                display_recommendations(data)
            
            print()
            print("=" * 100)
            print("✅ Router自己分析取得完了")
            print("=" * 100)
        else:
            print(f"❌ HTTPエラー: {response.status_code}")
            print(response.text)
    
    except requests.exceptions.ConnectionError:
        print(f"❌ Hub APIに接続できません: {HUB_URL}")
        print("   Hub APIが起動しているか確認してください")
    except Exception as e:
        print(f"❌ エラーが発生しました: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()












