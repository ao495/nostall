"""
get_detailed_swarm_log.py
アリ構造の詳細ログ（生ログ）を取得するスクリプト

latency、成功率、task種別などの詳細情報を表示
"""

import sys
import os
import requests
import json
from pathlib import Path
from datetime import datetime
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


def get_mini_list():
    """Mini一覧を取得"""
    try:
        response = requests.get(f"{HUB_URL}/api/minis/list", timeout=5)
        if response.status_code == 200:
            data = response.json()
            if data.get("status") == "ok":
                return data.get("minis", {})
    except Exception as e:
        print(f"❌ Mini一覧取得エラー: {e}")
    return {}


def get_dispatch_logs():
    """Dispatchログを取得"""
    try:
        # dispatch_log.jsonlを直接読み込む
        log_file = project_root / "no_stall_ai" / "no_stall" / "reports" / "dispatch_log.jsonl"
        if log_file.exists():
            logs = []
            with open(log_file, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            logs.append(json.loads(line))
                        except:
                            pass
            return logs[-20:]  # 最新20件
    except Exception as e:
        print(f"⚠️ Dispatchログ取得エラー: {e}")
    return []


def get_metrics_logs():
    """Metricsログを取得"""
    try:
        # metrics_log.jsonlを直接読み込む
        log_file = project_root / "no_stall_ai" / "no_stall" / "reports" / "metrics_log.jsonl"
        if log_file.exists():
            logs = []
            with open(log_file, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            logs.append(json.loads(line))
                        except:
                            pass
            return logs[-20:]  # 最新20件
    except Exception as e:
        print(f"⚠️ Metricsログ取得エラー: {e}")
    return []


def analyze_mini_performance(minis):
    """Miniのパフォーマンスを分析"""
    analysis = {}
    
    for mini_id, mini_info in minis.items():
        latency = mini_info.get("delay_sec", 0) * 1000  # ms
        status = mini_info.get("status", "unknown")
        role = mini_info.get("role", "unknown")
        load_score = mini_info.get("load_score", 0.0)
        health = mini_info.get("health", "unknown")
        last_seen = mini_info.get("last_seen", "-")
        
        analysis[mini_id] = {
            "latency_ms": latency,
            "status": status,
            "role": role,
            "load_score": load_score,
            "health": health,
            "last_seen": last_seen,
        }
    
    return analysis


def main():
    """メイン処理"""
    print("\n" + "=" * 80)
    print("🔍 アリ構造 詳細ログ分析（生ログ）")
    print("=" * 80)
    print(f"📅 取得時刻: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Mini一覧を取得
    minis = get_mini_list()
    
    if not minis:
        print("❌ Miniが見つかりません")
        return
    
    print(f"📊 登録Mini数: {len(minis)}体")
    print()
    
    # Miniのパフォーマンス分析
    print("🐜 【Mini詳細情報（生ログ）】")
    print("-" * 80)
    
    performance = analyze_mini_performance(minis)
    
    # レイテンシでソート
    sorted_minis = sorted(performance.items(), key=lambda x: x[1]["latency_ms"])
    
    print("\n📈 【レイテンシ順（低い順）】")
    for i, (mini_id, perf) in enumerate(sorted_minis[:10], 1):
        latency = perf["latency_ms"]
        status = perf["status"]
        role = perf["role"]
        load_score = perf["load_score"]
        health = perf["health"]
        
        # エリート候補判定
        elite_marker = ""
        if latency < 500 and status in ["idle", "busy"]:
            elite_marker = " ⭐ ELITE候補"
        elif latency > 2000:
            elite_marker = " ⚠️ 高レイテンシ"
        
        print(f"{i:2d}. {mini_id}")
        print(f"    レイテンシ: {latency:.2f}ms | ステータス: {status} | 役割: {role}")
        print(f"    ロードスコア: {load_score:.2f} | ヘルス: {health}{elite_marker}")
    
    print()
    print("-" * 80)
    
    # 統計情報
    latencies = [p["latency_ms"] for p in performance.values()]
    if latencies:
        avg_latency = sum(latencies) / len(latencies)
        min_latency = min(latencies)
        max_latency = max(latencies)
        
        print("\n📊 【統計情報】")
        print(f"  平均レイテンシ: {avg_latency:.2f}ms")
        print(f"  最小レイテンシ: {min_latency:.2f}ms")
        print(f"  最大レイテンシ: {max_latency:.2f}ms")
        print(f"  レイテンシ分散: {max_latency - min_latency:.2f}ms")
    
    # 役割別統計
    role_stats = defaultdict(list)
    for mini_id, perf in performance.items():
        role = perf["role"]
        role_stats[role].append(perf["latency_ms"])
    
    print("\n🐜 【役割別レイテンシ】")
    for role, latencies in role_stats.items():
        if latencies:
            avg = sum(latencies) / len(latencies)
            print(f"  {role}: 平均 {avg:.2f}ms ({len(latencies)}体)")
    
    # Dispatchログ
    dispatch_logs = get_dispatch_logs()
    if dispatch_logs:
        print("\n📋 【Dispatchログ（最新5件）】")
        for log in dispatch_logs[-5:]:
            mini_id = log.get("mini_id", "unknown")
            task = log.get("task", "unknown")
            timestamp = log.get("timestamp", "-")
            success = log.get("success", False)
            latency = log.get("latency_ms", 0)
            
            success_marker = "✅" if success else "❌"
            print(f"  {success_marker} {mini_id} | {task} | {latency:.2f}ms | {timestamp}")
    
    # Metricsログ
    metrics_logs = get_metrics_logs()
    if metrics_logs:
        print("\n📈 【Metricsログ（最新5件）】")
        for log in metrics_logs[-5:]:
            mini_id = log.get("mini_id", "unknown")
            metric_type = log.get("type", "unknown")
            value = log.get("value", 0)
            timestamp = log.get("timestamp", "-")
            print(f"  {mini_id} | {metric_type}: {value} | {timestamp}")
    
    print()
    print("=" * 80)
    print("✅ 詳細ログ分析完了")
    print("=" * 80)
    print()


if __name__ == "__main__":
    main()












