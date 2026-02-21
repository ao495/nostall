"""
check_router_stats.py
Router統計情報確認スクリプト（operation別Mini採用ヒートマップ）
"""

import sys
import os
import requests
from pathlib import Path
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


def main():
    """メイン処理"""
    print("\n" + "=" * 80)
    print("📊 Router統計情報（operation別Mini採用ヒートマップ）")
    print("=" * 80)
    print()
    
    try:
        # Router統計情報を取得
        response = requests.get(f"{HUB_URL}/api/router/stats", timeout=5)
        if response.status_code == 200:
            data = response.json()
            
            if data.get("status") == "ok":
                print("📈 【全体統計】")
                print(f"  総Dispatch数: {data['total_dispatches']}")
                print(f"  ユニークoperation数: {data['unique_operations']}")
                print(f"  ユニークMini数: {data['unique_minis']}")
                print()
                
                heatmap = data.get("heatmap", {})
                
                if heatmap:
                    print("🔥 【operation別Mini採用ヒートマップ】")
                    print("-" * 80)
                    
                    for operation, mini_data in heatmap.items():
                        print(f"\n📋 Operation: {operation}")
                        
                        # 使用率でソート
                        sorted_minis = sorted(
                            mini_data.items(),
                            key=lambda x: x[1]["usage_rate"],
                            reverse=True
                        )
                        
                        for mini_id, stats in sorted_minis[:5]:  # 上位5位まで
                            count = stats["count"]
                            success_rate = stats["success_rate"]
                            usage_rate = stats["usage_rate"]
                            
                            # 成功マーカー
                            success_marker = "✅" if success_rate > 0.8 else "⚠️" if success_rate > 0.5 else "❌"
                            
                            print(f"  {success_marker} {mini_id}")
                            print(f"     採用回数: {count}回 | 採用率: {usage_rate:.1%} | 成功率: {success_rate:.1%}")
                    
                    print()
                    print("-" * 80)
                    
                    # 分析結果
                    print("\n🔍 【分析結果】")
                    
                    # 各operationで最も採用されているMini
                    for operation, mini_data in heatmap.items():
                        if mini_data:
                            top_mini = max(
                                mini_data.items(),
                                key=lambda x: x[1]["usage_rate"]
                            )
                            mini_id, stats = top_mini
                            print(f"  {operation}: {mini_id} (採用率 {stats['usage_rate']:.1%})")
                else:
                    print("⚠️ ヒートマップデータがありません（まだDispatchが実行されていない可能性があります）")
                
                print()
                print("=" * 80)
                print("✅ Router統計情報取得完了")
                print("=" * 80)
            else:
                print(f"❌ エラー: {data.get('message', 'Unknown error')}")
        else:
            print(f"❌ HTTPエラー: {response.status_code}")
    
    except Exception as e:
        print(f"❌ エラーが発生しました: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()












