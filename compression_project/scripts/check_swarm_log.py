"""
check_swarm_log.py
アリ構造のログを確認するCLIスクリプト

使い方:
    python scripts/check_swarm_log.py
"""

import sys
import os
from pathlib import Path

# WindowsでUTF-8出力を有効化
if sys.platform == "win32":
    try:
        # UTF-8エンコーディングを設定
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8')
        if hasattr(sys.stderr, 'reconfigure'):
            sys.stderr.reconfigure(encoding='utf-8')
        # 環境変数も設定
        os.environ['PYTHONIOENCODING'] = 'utf-8'
    except Exception:
        pass  # 設定できない場合はそのまま続行

# プロジェクトルートをパスに追加
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from no_stall_ai.no_stall.mini_services.swarm_log_viewer import SwarmLogViewer


def main():
    """メイン処理"""
    print("🐜 アリ構造ログ確認ツール")
    print("=" * 80)
    print()
    
    viewer = SwarmLogViewer()
    
    try:
        # ログを出力
        viewer.print_status_log()
        
        # ヘルスサマリーを取得して表示
        health = viewer.get_health_summary()
        print("📋 【ヘルスサマリー】")
        print(f"  全体ヘルス: {health['health_icon']} {health['health_level']} (スコア: {health['overall_health_score']:.2f})")
        print(f"  総Mini数: {health['total_minis']}体")
        print(f"  アクティブ: {health['active_count']}体")
        print(f"  異常: {health['stale_count']}体")
        print()
        
        # 役割別のヘルス状況
        print("🐜 【役割別ヘルス】")
        role_names = {
            "worker": "👷 Worker",
            "builder": "🏗️ Builder",
            "scout": "🔍 Scout",
            "queen": "👑 Queen",
            "optimizer": "⚡ Optimizer",
        }
        
        for role, role_name in role_names.items():
            if role in health["role_health"]:
                role_info = health["role_health"][role]
                score = role_info["health_score"]
                has_issues = role_info["has_issues"]
                
                icon = "✅" if score >= 0.8 else "⚠️" if score >= 0.5 else "❌"
                issue_text = " (問題あり)" if has_issues else ""
                
                print(f"  {icon} {role_name}: スコア {score:.2f}{issue_text}")
        
        print()
        print("=" * 80)
        
    except Exception as e:
        print(f"❌ エラーが発生しました: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

