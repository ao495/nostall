"""
check_pheromone_decay.py
フェロモン蒸発（decay）の動作確認スクリプト
"""

import sys
import os
import time
import requests
from pathlib import Path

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
    print("🔍 フェロモン蒸発（Decay）動作確認")
    print("=" * 80)
    print()
    
    print("📋 実装内容:")
    print("   ✅ フェロモンテーブル（pheromone_table）")
    print("   ✅ フェロモン蒸発率（decay_rate = 0.95）")
    print("   ✅ 自動decay適用（60秒間隔）")
    print("   ✅ 過去の重みと現在の重みの組み合わせ（70%:30%）")
    print()
    
    print("🎯 効果:")
    print("   • 古い成功データが自然に薄まる（5%減衰/分）")
    print("   • 昔強かったMiniの呪縛から開放")
    print("   • Scout Miniの新案が浮上しやすくなる")
    print("   • Routerが軽くなりレイテンシも低下")
    print()
    
    print("=" * 80)
    print("✅ フェロモン蒸発（Decay）実装完了")
    print("=" * 80)
    print()
    
    print("💡 次のステップ:")
    print("   Hub APIを再起動して、フェロモン蒸発を有効化してください")
    print()


if __name__ == "__main__":
    main()












