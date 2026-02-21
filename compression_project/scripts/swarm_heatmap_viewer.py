"""
swarm_heatmap_viewer.py
スウォームヒートマップ可視化ツール（Mini × Operation × Load）

Miniたちの生態を可視化するCLIツール
- どのMiniがどのOperationで活躍しているか
- 負荷の分布
- 疲労の状態
- ELOレートの分布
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


def get_heatmap_color(value: float, max_value: float, reverse: bool = False) -> str:
    """ヒートマップ用の色を取得（ASCIIアート）"""
    if max_value == 0:
        return "  "
    
    ratio = value / max_value
    if reverse:
        ratio = 1.0 - ratio
    
    if ratio >= 0.9:
        return "██"
    elif ratio >= 0.7:
        return "▓▓"
    elif ratio >= 0.5:
        return "▒▒"
    elif ratio >= 0.3:
        return "░░"
    elif ratio > 0:
        return "··"
    else:
        return "  "


def format_mini_id(mini_id: str, max_len: int = 30) -> str:
    """Mini IDをフォーマット"""
    if len(mini_id) > max_len:
        return mini_id[:max_len-3] + "..."
    return mini_id.ljust(max_len)


def display_matrix_view(heatmap_data: Dict):
    """マトリクス形式で表示"""
    matrix = heatmap_data.get("matrix", [])
    operations = heatmap_data.get("operations", [])
    
    if not matrix or not operations:
        print("⚠️  ヒートマップデータがありません")
        return
    
    print("\n" + "=" * 120)
    print("🔥 スウォームヒートマップ（Mini × Operation × Load）")
    print("=" * 120)
    print()
    
    # ヘッダー
    header = "Mini ID".ljust(35)
    for op in operations:
        header += f" {op[:15]:<15}"
    print(header)
    print("-" * 120)
    
    # 各行を表示
    for row in matrix:
        mini_id = row.get("mini_id", "unknown")
        mini_str = format_mini_id(mini_id, 35)
        line = mini_str
        
        for op in operations:
            op_data = row.get(op, {})
            count = op_data.get("count", 0)
            success_rate = op_data.get("success_rate", 0.0)
            load = op_data.get("load", 0.0)
            fatigue = op_data.get("fatigue", 0.0)
            elo = op_data.get("elo_rating", 1500.0)
            
            # カウントを表示（最大3桁）
            if count > 0:
                count_str = f"{count:3d}"
                # 成功率で色付け
                if success_rate >= 0.8:
                    count_str = f"✅{count:3d}"
                elif success_rate >= 0.5:
                    count_str = f"⚠️{count:3d}"
                else:
                    count_str = f"❌{count:3d}"
            else:
                count_str = "   "
            
            line += f" {count_str:<15}"
        
        print(line)
    
    print()
    print("-" * 120)
    print("凡例: ✅=成功率80%以上, ⚠️=成功率50-80%, ❌=成功率50%未満")
    print()


def display_detailed_stats(heatmap_data: Dict):
    """詳細統計を表示"""
    matrix = heatmap_data.get("matrix", [])
    operations = heatmap_data.get("operations", [])
    
    if not matrix:
        return
    
    print("\n" + "=" * 120)
    print("📊 詳細統計")
    print("=" * 120)
    print()
    
    # Operationごとの統計
    print("【Operation別統計】")
    for op in operations:
        total_count = 0
        total_success = 0
        total_load = 0.0
        mini_count = 0
        
        for row in matrix:
            op_data = row.get(op, {})
            count = op_data.get("count", 0)
            success_rate = op_data.get("success_rate", 0.0)
            load = op_data.get("load", 0.0)
            
            if count > 0:
                total_count += count
                total_success += int(count * success_rate)
                total_load += load
                mini_count += 1
        
        if total_count > 0:
            avg_success_rate = total_success / total_count
            avg_load = total_load / mini_count if mini_count > 0 else 0.0
            print(f"  {op}")
            print(f"    総実行回数: {total_count}回")
            print(f"    平均成功率: {avg_success_rate:.1%}")
            print(f"    平均負荷: {avg_load:.2f}")
            print(f"    使用Mini数: {mini_count}体")
            print()
    
    # Miniごとの統計
    print("【Mini別統計（上位10位）】")
    mini_totals = []
    for row in matrix:
        mini_id = row.get("mini_id", "unknown")
        total_count = 0
        total_success = 0
        total_load = 0.0
        max_fatigue = 0.0
        avg_elo = 0.0
        op_count = 0
        
        for op in operations:
            op_data = row.get(op, {})
            count = op_data.get("count", 0)
            success_rate = op_data.get("success_rate", 0.0)
            load = op_data.get("load", 0.0)
            fatigue = op_data.get("fatigue", 0.0)
            elo = op_data.get("elo_rating", 1500.0)
            
            if count > 0:
                total_count += count
                total_success += int(count * success_rate)
                total_load += load
                max_fatigue = max(max_fatigue, fatigue)
                avg_elo += elo
                op_count += 1
        
        if total_count > 0:
            avg_success_rate = total_success / total_count
            avg_load = total_load / op_count if op_count > 0 else 0.0
            avg_elo = avg_elo / op_count if op_count > 0 else 1500.0
            
            mini_totals.append({
                "mini_id": mini_id,
                "total_count": total_count,
                "avg_success_rate": avg_success_rate,
                "avg_load": avg_load,
                "max_fatigue": max_fatigue,
                "avg_elo": avg_elo,
            })
    
    # 総実行回数でソート
    mini_totals.sort(key=lambda x: x["total_count"], reverse=True)
    
    for i, stats in enumerate(mini_totals[:10], 1):
        print(f"  {i}. {format_mini_id(stats['mini_id'], 40)}")
        print(f"     総実行回数: {stats['total_count']}回")
        print(f"     平均成功率: {stats['avg_success_rate']:.1%}")
        print(f"     平均負荷: {stats['avg_load']:.2f}")
        print(f"     最大疲労: {stats['max_fatigue']:.1%}")
        print(f"     平均ELO: {stats['avg_elo']:.0f}")
        print()


def display_heatmap_visualization(heatmap_data: Dict, metric: str = "count"):
    """ヒートマップを視覚化"""
    matrix = heatmap_data.get("matrix", [])
    operations = heatmap_data.get("operations", [])
    
    if not matrix or not operations:
        return
    
    print("\n" + "=" * 120)
    print(f"📈 ヒートマップ可視化（{metric}）")
    print("=" * 120)
    print()
    
    # 最大値を計算
    max_value = 0.0
    for row in matrix:
        for op in operations:
            op_data = row.get(op, {})
            value = op_data.get(metric, 0.0)
            if isinstance(value, (int, float)):
                max_value = max(max_value, value)
    
    if max_value == 0:
        print("⚠️  データがありません")
        return
    
    # ヘッダー
    header = "Mini ID".ljust(35)
    for op in operations:
        header += f" {op[:10]:<10}"
    print(header)
    print("-" * 120)
    
    # 各行を表示
    for row in matrix:
        mini_id = row.get("mini_id", "unknown")
        mini_str = format_mini_id(mini_id, 35)
        line = mini_str
        
        for op in operations:
            op_data = row.get(op, {})
            value = op_data.get(metric, 0.0)
            color = get_heatmap_color(value, max_value)
            line += f" {color}"
        
        print(line)
    
    print()
    print("-" * 120)
    print(f"凡例: ██=最高, ▓▓=高, ▒▒=中, ░░=低, ··=最低,   =なし")
    print()


def main():
    """メイン処理"""
    import argparse
    
    parser = argparse.ArgumentParser(description="スウォームヒートマップ可視化ツール")
    parser.add_argument(
        "--window-hours",
        type=int,
        default=24,
        help="集計対象の時間ウィンドウ（時間、デフォルト: 24時間）"
    )
    parser.add_argument(
        "--view",
        type=str,
        choices=["matrix", "detailed", "visual"],
        default="matrix",
        help="表示形式（matrix: マトリクス, detailed: 詳細統計, visual: 視覚化）"
    )
    parser.add_argument(
        "--metric",
        type=str,
        choices=["count", "success_rate", "load", "fatigue", "elo_rating"],
        default="count",
        help="視覚化するメトリクス（visual表示時）"
    )
    
    args = parser.parse_args()
    
    window_seconds = args.window_hours * 3600
    
    try:
        # APIからヒートマップを取得
        params = {
            "window_seconds": window_seconds,
        }
        
        response = requests.get(f"{HUB_URL}/api/swarm/heatmap", params=params, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            
            if "error" in data:
                print(f"❌ エラー: {data['error']}")
                return
            
            if args.view == "matrix":
                display_matrix_view(data)
                display_detailed_stats(data)
            elif args.view == "detailed":
                display_detailed_stats(data)
            elif args.view == "visual":
                display_heatmap_visualization(data, metric=args.metric)
            
            print()
            print("=" * 120)
            print("✅ スウォームヒートマップ取得完了")
            print("=" * 120)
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












