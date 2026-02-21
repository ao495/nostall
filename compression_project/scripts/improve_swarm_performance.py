"""
improve_swarm_performance.py
アリ構造のパフォーマンス改善スクリプト

ユーザーの提案に基づいて：
1. 役割のズレを起こす（ランダム変異シード）
2. Scout（探索係）Miniを追加
3. Routerにフェロモン形式の重み付けを追加
"""

import sys
import os
import json
import random
from pathlib import Path
from typing import Dict, Any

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

from no_stall_ai.no_stall.mini_services.swarm_log_viewer import SwarmLogViewer


def inject_random_variations(mini_id: str, base_config: Dict[str, Any]) -> Dict[str, Any]:
    """
    ① 役割のズレを起こす（ランダム変異シード）
    
    Miniにランダムで微差を注入する：
    - heuristic_weight を微調整
    - retry回数を1〜3でランダム化
    - timeoutを微妙に変える
    - probing_frequency に偏差をつける
    """
    variations = {
        "heuristic_weight": base_config.get("heuristic_weight", 1.0) * random.uniform(0.8, 1.2),
        "retry_count": random.randint(1, 3),
        "timeout_ms": base_config.get("timeout_ms", 5000) * random.uniform(0.7, 1.3),
        "probing_frequency": base_config.get("probing_frequency", 10) + random.randint(-3, 3),
        "variation_seed": hash(mini_id) % 1000,  # Mini IDベースのシード
    }
    
    return {**base_config, **variations}


def create_scout_mini_config() -> Dict[str, Any]:
    """
    ② Scout（探索係）Miniを1体だけ追加する
    
    1体だけ特別仕様にする：
    - 常に初期案をランダム生成
    - 新しい探索ルートを提案
    - 成功すれば"Elite"に昇格
    """
    return {
        "mini_type": "scout",
        "role": "scout",
        "specialization": "exploration",
        "heuristic_weight": 0.5,  # 低め（探索重視）
        "retry_count": 1,  # 少なめ（速攻）
        "timeout_ms": 3000,  # 短め
        "probing_frequency": 5,  # 高め（頻繁に探索）
        "random_exploration_rate": 0.3,  # 30%の確率でランダム探索
        "elite_promotion_threshold": 0.8,  # 成功率80%でエリート昇格
    }


def calculate_pheromone_weight(success_rate: float, latency_ms: float, recent_stability: float) -> float:
    """
    ③ Routerに"フェロモン形式"の重み付け追加
    
    式: routing_weight = (success_rate^2 / latency) × recent_stability
    """
    if latency_ms <= 0:
        latency_ms = 1.0  # ゼロ除算防止
    
    # success_rate^2 / latency の部分
    speed_factor = (success_rate ** 2) / latency_ms
    
    # recent_stability を掛ける
    pheromone_weight = speed_factor * recent_stability
    
    return pheromone_weight


def analyze_and_suggest_improvements():
    """現在の状態を分析して改善提案を出力"""
    viewer = SwarmLogViewer()
    
    print("\n" + "=" * 80)
    print("🔧 アリ構造 パフォーマンス改善分析")
    print("=" * 80)
    print()
    
    # 現在のステータスを取得
    status = viewer.get_swarm_status()
    minis = {}
    
    try:
        import requests
        response = requests.get("http://127.0.0.1:8100/api/minis/list", timeout=5)
        if response.status_code == 200:
            data = response.json()
            if data.get("status") == "ok":
                minis = data.get("minis", {})
    except:
        pass
    
    if not minis:
        print("❌ Mini情報を取得できませんでした")
        return
    
    # レイテンシ分析
    latencies = []
    for mini_id, mini_info in minis.items():
        latency = mini_info.get("delay_sec", 0) * 1000
        latencies.append((mini_id, latency))
    
    latencies.sort(key=lambda x: x[1])
    
    print("📊 【現在の状態分析】")
    print(f"  総Mini数: {len(minis)}体")
    if latencies:
        avg_latency = sum(l[1] for l in latencies) / len(latencies)
        min_latency = latencies[0][1]
        max_latency = latencies[-1][1]
        print(f"  平均レイテンシ: {avg_latency:.2f}ms")
        print(f"  最小レイテンシ: {min_latency:.2f}ms ({latencies[0][0]})")
        print(f"  最大レイテンシ: {max_latency:.2f}ms ({latencies[-1][0]})")
        print(f"  レイテンシ分散: {max_latency - min_latency:.2f}ms")
    
    print()
    print("🎯 【改善提案】")
    print()
    
    # ① ランダム変異シードの注入
    print("1️⃣ 【役割のズレを起こす（ランダム変異シード）】")
    print("   各Miniに以下の微差を注入:")
    print("   - heuristic_weight: 0.8〜1.2倍のランダム")
    print("   - retry_count: 1〜3のランダム")
    print("   - timeout_ms: 0.7〜1.3倍のランダム")
    print("   - probing_frequency: ±3のランダム")
    print()
    
    # エリート候補の特定
    if latencies:
        elite_candidates = [l for l in latencies if l[1] < 4000][:3]
        if elite_candidates:
            print("   ⭐ エリート候補（低レイテンシ）:")
            for mini_id, latency in elite_candidates:
                print(f"      - {mini_id}: {latency:.2f}ms")
        print()
    
    # ② Scout Miniの追加
    print("2️⃣ 【Scout（探索係）Miniを1体追加】")
    scout_config = create_scout_mini_config()
    print("   設定:")
    for key, value in scout_config.items():
        print(f"      {key}: {value}")
    print()
    
    # ③ フェロモン形式の重み付け
    print("3️⃣ 【Routerにフェロモン形式の重み付け追加】")
    print("   式: routing_weight = (success_rate^2 / latency) × recent_stability")
    print()
    print("   例:")
    print("   - success_rate=0.9, latency=400ms, stability=0.95")
    print(f"     → weight = {calculate_pheromone_weight(0.9, 400, 0.95):.4f}")
    print("   - success_rate=0.5, latency=2000ms, stability=0.7")
    print(f"     → weight = {calculate_pheromone_weight(0.5, 2000, 0.7):.4f}")
    print()
    
    # 期待される改善
    if latencies:
        current_avg = sum(l[1] for l in latencies) / len(latencies)
        expected_improvement = current_avg * 0.6  # 40%改善を期待
        
        print("📈 【期待される改善】")
        print(f"   現在の平均レイテンシ: {current_avg:.2f}ms")
        print(f"   改善後の予想レイテンシ: {expected_improvement:.2f}ms")
        print(f"   改善率: 約40% ({(current_avg - expected_improvement) / current_avg * 100:.1f}%削減)")
        print()
    
    print("=" * 80)
    print("✅ 改善分析完了")
    print("=" * 80)
    print()


if __name__ == "__main__":
    analyze_and_suggest_improvements()












