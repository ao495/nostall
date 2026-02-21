"""
create_mini_swarm.py
Mini大量生成スクリプト

コマンドラインからMini大量構成を作成
"""

import argparse
import sys
from pathlib import Path

# パスを追加
sys.path.insert(0, str(Path(__file__).parent))

from no_stall_ai.no_stall.mini_swarm_manager import MiniSwarmManager


def main():
    parser = argparse.ArgumentParser(description="Create Mini Swarm")
    parser.add_argument(
        "--template",
        choices=["template10", "swarm50", "custom"],
        required=True,
        help="Template type"
    )
    parser.add_argument(
        "--clarify",
        type=int,
        default=0,
        help="Number of Clarify minis (for custom)"
    )
    parser.add_argument(
        "--commit",
        type=int,
        default=0,
        help="Number of Commit minis (for custom)"
    )
    parser.add_argument(
        "--inspector",
        type=int,
        default=0,
        help="Number of Inspector minis (for custom)"
    )
    parser.add_argument(
        "--reviewer",
        type=int,
        default=0,
        help="Number of Reviewer minis (for custom)"
    )
    parser.add_argument(
        "--optimizer",
        type=int,
        default=0,
        help="Number of Optimizer minis (for custom)"
    )
    parser.add_argument(
        "--optimize",
        action="store_true",
        help="Auto-optimize based on PC specifications"
    )
    parser.add_argument(
        "--target-count",
        type=int,
        default=None,
        help="Target mini count (for optimize mode)"
    )
    
    args = parser.parse_args()
    
    # SwarmManagerを初期化
    swarm_manager = MiniSwarmManager()
    
    # システムキャパシティを表示
    capacity = swarm_manager.get_system_capacity()
    print("\n" + "="*60)
    print("システムキャパシティ")
    print("="*60)
    print(f"CPU物理コア数: {capacity['cpu']['physical_cores']}")
    print(f"CPU論理コア数: {capacity['cpu']['logical_cores']}")
    print(f"メモリ: {capacity['memory']['total_gb']:.1f}GB")
    print(f"推奨Mini数（安全）: {capacity['recommendations']['mini_count_safe']}")
    print(f"推奨Mini数（最大）: {capacity['recommendations']['mini_count_max']}")
    print("="*60 + "\n")
    
    # 最適化モード
    if args.optimize:
        print("PCスペックに基づいて最適化されたMini構成を生成中...")
        
        # 最適化推奨を取得
        recommendation = swarm_manager.get_optimization_recommendation()
        
        print("\n" + "="*60)
        print("最適化推奨")
        print("="*60)
        print(f"推奨アクション: {recommendation['recommendation']}")
        print(f"最適Mini数: {recommendation['optimal_count']}体")
        print(f"推奨Mini数: {recommendation['recommended_count']}体")
        print(f"安全値: {recommendation['safe_count']}体")
        print(f"最大値: {recommendation['max_count']}体")
        print(f"メモリベース最大値: {recommendation['memory_based_max']}体")
        print("\n推奨構成:")
        comp = recommendation['composition']
        print(f"  Clarify: {comp['clarify']}体")
        print(f"  Commit: {comp['commit']}体")
        print(f"  Inspector: {comp['inspector']}体")
        print(f"  Reviewer: {comp['reviewer']}体")
        print(f"  Optimizer: {comp['optimizer']}体")
        print("\n根拠:")
        for key, value in recommendation['reasoning'].items():
            print(f"  {key}: {value}")
        print("="*60 + "\n")
        
        # 最適化された構成を生成
        result = swarm_manager.create_optimized_swarm(
            target_count=args.target_count or recommendation['recommended_count']
        )
        
        print(f"✅ {result['count']}個のMiniを作成しました")
        print("\n作成されたMini:")
        for i, mini_name in enumerate(result['created_minis'], 1):
            print(f"  {i}. {mini_name}")
        
        print(f"\n次のステップ:")
        print(f"  python -m no_stall_ai.no_stall.mini_manager start")
        return
    
    # テンプレートに応じて生成
    if args.template == "template10":
        print("Mini10体構成テンプレートを作成中...")
        created = swarm_manager.create_template_10()
        print(f"✅ {len(created)}個のMiniを作成しました")
        
    elif args.template == "swarm50":
        print("Mini50体構成（アリ構造フル実装）を作成中...")
        created = swarm_manager.create_swarm_50()
        print(f"✅ {len(created)}個のMiniを作成しました")
        
    elif args.template == "custom":
        total = args.clarify + args.commit + args.inspector + args.reviewer + args.optimizer
        if total == 0:
            print("❌ エラー: カスタム構成では少なくとも1つのMiniタイプを指定してください")
            sys.exit(1)
        
        print(f"カスタム構成を作成中...")
        print(f"  Clarify: {args.clarify}")
        print(f"  Commit: {args.commit}")
        print(f"  Inspector: {args.inspector}")
        print(f"  Reviewer: {args.reviewer}")
        print(f"  Optimizer: {args.optimizer}")
        
        created = swarm_manager.create_swarm_custom(
            clarify_count=args.clarify,
            commit_count=args.commit,
            inspector_count=args.inspector,
            reviewer_count=args.reviewer,
            optimizer_count=args.optimizer,
        )
        print(f"✅ {len(created)}個のMiniを作成しました")
    
    # 作成されたMiniの一覧
    print("\n作成されたMini:")
    for i, mini_name in enumerate(created, 1):
        print(f"  {i}. {mini_name}")
    
    print(f"\n次のステップ:")
    print(f"  python -m no_stall_ai.no_stall.mini_manager start")


if __name__ == "__main__":
    main()

