"""
check_generation_status.py
世代管理ステータス確認スクリプト
"""

import sys
import os
import requests
from pathlib import Path
from datetime import datetime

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
    print("🧬 世代管理ステータス確認")
    print("=" * 80)
    print()
    
    try:
        # 世代管理ステータスを取得
        response = requests.get(f"{HUB_URL}/api/generation/status", timeout=5)
        if response.status_code == 200:
            data = response.json()
            
            if data.get("status") == "ok":
                print("📊 【世代管理ステータス】")
                print(f"  総Mini数: {data['total_minis']}体")
                print(f"  Dispatch回数: {data['dispatch_count']}/{data['dispatch_threshold']}")
                
                next_gen_time = data.get("next_generation_time", 0)
                if next_gen_time:
                    next_gen_dt = datetime.fromtimestamp(next_gen_time)
                    print(f"  次世代交代予定時刻: {next_gen_dt.strftime('%Y-%m-%d %H:%M:%S')}")
                
                print()
                print("🧬 【Mini適応度ランキング（上位10位）】")
                print("-" * 80)
                
                minis = data.get("minis", [])
                for i, mini in enumerate(minis[:10], 1):
                    mini_id = mini["mini_id"]
                    fitness = mini["fitness"]
                    generation = mini["generation"]
                    success_rate = mini["success_rate"]
                    avg_latency = mini["avg_latency"]
                    
                    # エリート候補判定
                    elite_marker = ""
                    if fitness > 0.8:
                        elite_marker = " ⭐ ELITE"
                    elif fitness < 0.3:
                        elite_marker = " ⚠️ 淘汰候補"
                    
                    print(f"{i:2d}. {mini_id}")
                    print(f"    適応度: {fitness:.3f} | 世代: {generation} | 成功率: {success_rate:.2%} | レイテンシ: {avg_latency:.1f}ms{elite_marker}")
                
                if len(minis) > 10:
                    print(f"\n  ... 他 {len(minis) - 10}体")
                
                print()
                print("=" * 80)
                print("✅ 世代管理ステータス取得完了")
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












