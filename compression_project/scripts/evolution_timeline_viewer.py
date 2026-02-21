"""
evolution_timeline_viewer.py
進化タイムライン可視化ツール（Evolution Timeline Viewer）

Miniたちの進化の歴史を時系列で表示するCLIツール
- どの世代で誕生し
- どんな変異をし
- どんな相性を持ち
- どのタスクで活躍し
- いつ淘汰され
- どのコンビが長生きし
- どのMiniがスターになり
- ELOレートがどう変わったか
"""

import sys
import os
import requests
from pathlib import Path
from datetime import datetime, timedelta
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

# イベントタイプのアイコン
EVENT_ICONS = {
    "generation": "🌟",
    "mutation": "🧬",
    "synergy": "💫",
    "elo": "⭐",
    "fatigue": "😴",
    "elimination": "💀",
    "fitness": "📈",
    "cooldown": "❄️",
}

# イベントタイプの説明
EVENT_DESCRIPTIONS = {
    "generation": "新世代誕生",
    "mutation": "変異",
    "synergy": "相性発見",
    "elo": "ELOレート変化",
    "fatigue": "疲労変化",
    "elimination": "淘汰",
    "fitness": "適応度変化",
    "cooldown": "クールダウン",
}


def format_timestamp(ts: str) -> str:
    """タイムスタンプを読みやすい形式に変換"""
    try:
        dt = datetime.fromisoformat(ts)
        now = datetime.now()
        diff = now - dt
        
        if diff.total_seconds() < 60:
            return f"{int(diff.total_seconds())}秒前"
        elif diff.total_seconds() < 3600:
            return f"{int(diff.total_seconds() / 60)}分前"
        elif diff.total_seconds() < 86400:
            return f"{int(diff.total_seconds() / 3600)}時間前"
        else:
            return dt.strftime("%m/%d %H:%M")
    except Exception:
        return ts


def format_event_data(event_type: str, data: Dict) -> str:
    """イベントデータを読みやすい形式に変換"""
    if event_type == "generation":
        generation = data.get("generation", "?")
        parent_id = data.get("parent_id", "なし")
        return f"世代{generation} | 親: {parent_id[:20]}..."
    
    elif event_type == "mutation":
        mutation_type = data.get("mutation_type", "unknown")
        fitness_change = data.get("fitness_change", 0.0)
        sign = "+" if fitness_change >= 0 else ""
        return f"変異タイプ: {mutation_type} | 適応度変化: {sign}{fitness_change:.3f}"
    
    elif event_type == "synergy":
        partner_id = data.get("partner_id", "?")
        success_rate = data.get("success_rate", 0.0)
        return f"パートナー: {partner_id[:20]}... | 成功率: {success_rate:.1%}"
    
    elif event_type == "elo":
        old_rating = data.get("old_rating", 0.0)
        new_rating = data.get("new_rating", 0.0)
        change = new_rating - old_rating
        sign = "+" if change >= 0 else ""
        return f"ELO: {old_rating:.0f} → {new_rating:.0f} ({sign}{change:.0f})"
    
    elif event_type == "fatigue":
        old_fatigue = data.get("old_fatigue", 0.0)
        new_fatigue = data.get("new_fatigue", 0.0)
        change = new_fatigue - old_fatigue
        sign = "+" if change >= 0 else ""
        return f"疲労: {old_fatigue:.1%} → {new_fatigue:.1%} ({sign}{change:.1%})"
    
    elif event_type == "elimination":
        reason = data.get("reason", "unknown")
        fitness = data.get("fitness", 0.0)
        return f"理由: {reason} | 最終適応度: {fitness:.3f}"
    
    elif event_type == "fitness":
        fitness = data.get("fitness", 0.0)
        change = data.get("change", 0.0)
        sign = "+" if change >= 0 else ""
        return f"適応度: {fitness:.3f} ({sign}{change:.3f})"
    
    elif event_type == "cooldown":
        reason = data.get("reason", "unknown")
        fatigue = data.get("fatigue", 0.0)
        return f"理由: {reason} | 疲労: {fatigue:.1%}"
    
    else:
        # その他のイベントはデータを簡潔に表示
        return str(data)[:80]


def display_timeline(timeline: List[Dict], group_by_mini: bool = False):
    """タイムラインを表示"""
    if not timeline:
        print("⚠️  タイムラインイベントがありません")
        return
    
    print("\n" + "=" * 100)
    print("📜 進化タイムライン（Evolution Timeline）")
    print("=" * 100)
    print()
    
    if group_by_mini:
        # Miniごとにグループ化
        mini_groups = defaultdict(list)
        for event in timeline:
            mini_id = event.get("mini_id", "unknown")
            mini_groups[mini_id].append(event)
        
        for mini_id, events in sorted(mini_groups.items()):
            print(f"\n🔹 Mini: {mini_id}")
            print("-" * 100)
            for event in events:
                event_type = event.get("event_type", "unknown")
                timestamp = event.get("timestamp", "")
                data = event.get("data", {})
                
                icon = EVENT_ICONS.get(event_type, "📌")
                desc = EVENT_DESCRIPTIONS.get(event_type, event_type)
                time_str = format_timestamp(timestamp)
                data_str = format_event_data(event_type, data)
                
                print(f"  [{time_str}] {icon} {desc}")
                print(f"      {data_str}")
    else:
        # 時系列順に表示
        for event in timeline:
            event_type = event.get("event_type", "unknown")
            mini_id = event.get("mini_id", "unknown")
            timestamp = event.get("timestamp", "")
            data = event.get("data", {})
            
            icon = EVENT_ICONS.get(event_type, "📌")
            desc = EVENT_DESCRIPTIONS.get(event_type, event_type)
            time_str = format_timestamp(timestamp)
            data_str = format_event_data(event_type, data)
            
            print(f"[{time_str}] {icon} {mini_id[:30]:<30} | {desc}")
            print(f"      {data_str}")
            print()


def display_statistics(timeline: List[Dict], event_stats: Dict[str, int]):
    """統計情報を表示"""
    print("\n" + "=" * 100)
    print("📊 統計情報")
    print("=" * 100)
    print()
    
    print(f"総イベント数: {len(timeline)}")
    print()
    
    print("イベント種別別統計:")
    for event_type, count in sorted(event_stats.items(), key=lambda x: x[1], reverse=True):
        icon = EVENT_ICONS.get(event_type, "📌")
        desc = EVENT_DESCRIPTIONS.get(event_type, event_type)
        print(f"  {icon} {desc}: {count}件")
    
    print()
    
    # Miniごとの統計
    mini_stats = defaultdict(lambda: {"count": 0, "types": defaultdict(int)})
    for event in timeline:
        mini_id = event.get("mini_id", "unknown")
        event_type = event.get("event_type", "unknown")
        mini_stats[mini_id]["count"] += 1
        mini_stats[mini_id]["types"][event_type] += 1
    
    print("Miniごとのイベント数（上位10位）:")
    sorted_minis = sorted(mini_stats.items(), key=lambda x: x[1]["count"], reverse=True)
    for mini_id, stats in sorted_minis[:10]:
        print(f"  {mini_id[:40]:<40} | {stats['count']}件")
        for event_type, count in sorted(stats["types"].items(), key=lambda x: x[1], reverse=True)[:3]:
            icon = EVENT_ICONS.get(event_type, "📌")
            print(f"    {icon} {EVENT_DESCRIPTIONS.get(event_type, event_type)}: {count}件")


def main():
    """メイン処理"""
    import argparse
    
    parser = argparse.ArgumentParser(description="進化タイムライン可視化ツール")
    parser.add_argument(
        "--window-hours",
        type=int,
        default=24,
        help="集計対象の時間ウィンドウ（時間、デフォルト: 24時間）"
    )
    parser.add_argument(
        "--event-types",
        type=str,
        help="フィルタするイベント種別（カンマ区切り、例: generation,mutation,elo）"
    )
    parser.add_argument(
        "--mini-id",
        type=str,
        help="特定のMini IDでフィルタ"
    )
    parser.add_argument(
        "--group-by-mini",
        action="store_true",
        help="Miniごとにグループ化して表示"
    )
    parser.add_argument(
        "--stats-only",
        action="store_true",
        help="統計情報のみ表示"
    )
    
    args = parser.parse_args()
    
    window_seconds = args.window_hours * 3600
    
    try:
        # APIからタイムラインを取得
        params = {
            "window_seconds": window_seconds,
        }
        if args.event_types:
            params["event_types"] = args.event_types
        if args.mini_id:
            params["mini_id"] = args.mini_id
        
        response = requests.get(f"{HUB_URL}/api/evolution/timeline", params=params, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            
            timeline = data.get("timeline", [])
            event_stats = data.get("event_stats", {})
            
            if args.stats_only:
                display_statistics(timeline, event_stats)
            else:
                display_timeline(timeline, group_by_mini=args.group_by_mini)
                display_statistics(timeline, event_stats)
            
            print()
            print("=" * 100)
            print("✅ 進化タイムライン取得完了")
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












