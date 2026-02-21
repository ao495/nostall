"""
Auto Depth Loop 検証用テストスクリプト

軽いタスクと重いタスクで深度が適切に切り替わるか確認する
"""
import requests
import json
from typing import Dict, Any


COMMANDER_URL = "http://127.0.0.1:8200/commander/run"


def test_light_task():
    """軽いタスク: 浅い深度になるか確認"""
    print("=" * 60)
    print("【STEP1】軽いタスクテスト")
    print("=" * 60)
    
    payload = {
        "text": "この文章を2〜3行で要約してください。",
        "operation": "summarize"
    }
    
    print(f"リクエスト: {json.dumps(payload, ensure_ascii=False, indent=2)}")
    print()
    
    try:
        response = requests.post(COMMANDER_URL, json=payload, timeout=60)
        response.raise_for_status()
        result = response.json()
        
        print("✅ レスポンス受信")
        print(f"used_depth: {result.get('used_depth', 'N/A')}")
        print(f"operation: {result.get('operation', 'N/A')}")
        print(f"status: {result.get('status', 'N/A')}")
        
        # 詳細情報があれば表示
        if 'clarify' in result:
            clarify_info = result['clarify']
            if isinstance(clarify_info, dict):
                print(f"clarify.needs_clarify: {clarify_info.get('needs_clarify', 'N/A')}")
        
        if 'commit' in result:
            commit_info = result['commit']
            if isinstance(commit_info, dict):
                print(f"commit.status: {commit_info.get('status', 'N/A')}")
        
        print()
        print("📊 期待値: used_depth が 2〜4 程度")
        print(f"   実際: {result.get('used_depth', 'N/A')}")
        
        return result
        
    except Exception as e:
        print(f"❌ エラー: {e}")
        return None


def test_heavy_task():
    """重いタスク: 深い深度になるか確認"""
    print("=" * 60)
    print("【STEP2】重いタスクテスト")
    print("=" * 60)
    
    payload = {
        "text": """NoStall Cluster と Shadow Commander と Auto Depth Loop を前提にして、
今後『API課金最適化＋AI会議＋自動進化』まで含めた全体アーキテクチャを設計してください。
コンポーネント、データフロー、ログ構造、将来の拡張ポイントも含めて整理してほしいです。""",
        "operation": "design"
    }
    
    print(f"リクエスト: {json.dumps(payload, ensure_ascii=False, indent=2)}")
    print()
    
    try:
        response = requests.post(COMMANDER_URL, json=payload, timeout=120)
        response.raise_for_status()
        result = response.json()
        
        print("✅ レスポンス受信")
        print(f"used_depth: {result.get('used_depth', 'N/A')}")
        print(f"operation: {result.get('operation', 'N/A')}")
        print(f"status: {result.get('status', 'N/A')}")
        
        # 詳細情報があれば表示
        if 'clarify' in result:
            clarify_info = result['clarify']
            if isinstance(clarify_info, dict):
                print(f"clarify.needs_clarify: {clarify_info.get('needs_clarify', 'N/A')}")
                multi_depth = clarify_info.get('multi_depth_result', {})
                if multi_depth:
                    print(f"clarify.ambiguity_score: {multi_depth.get('ambiguity_score', 'N/A')}")
        
        if 'commit' in result:
            commit_info = result['commit']
            if isinstance(commit_info, dict):
                print(f"commit.status: {commit_info.get('status', 'N/A')}")
        
        print()
        print("📊 期待値: used_depth が 8〜12 程度（軽いタスクより大きい）")
        print(f"   実際: {result.get('used_depth', 'N/A')}")
        
        return result
        
    except Exception as e:
        print(f"❌ エラー: {e}")
        return None


def test_clarify_mini_direct():
    """Clarify Mini を直接叩いてループ動作を確認"""
    print("=" * 60)
    print("【STEP3】Clarify Mini 直接テスト")
    print("=" * 60)
    
    # Clarify Mini のポートを確認（デフォルトは8001）
    clarify_url = "http://127.0.0.1:8001/clarify"
    
    payload = {
        "text": "この仕様のあいまいな点を洗い出してほしいです。仕様はこの後送ります。",
        "operation": "clarify",
        "options": {
            "depth": 6
        }
    }
    
    print(f"リクエスト: {json.dumps(payload, ensure_ascii=False, indent=2)}")
    print()
    
    try:
        response = requests.post(clarify_url, json=payload, timeout=60)
        response.raise_for_status()
        result = response.json()
        
        print("✅ レスポンス受信")
        print(f"used_depth: {result.get('used_depth', 'N/A')}")
        print(f"max_depth: {result.get('max_depth', 'N/A')}")
        print(f"status: {result.get('status', 'N/A')}")
        
        history = result.get('history', [])
        print(f"history.length: {len(history)}")
        if history:
            print("history の最初と最後:")
            print(f"  [0]: {history[0][:50]}...")
            print(f"  [-1]: {history[-1][:50]}...")
        
        print()
        print("📊 期待値:")
        print("  - used_depth が 1〜6 の範囲")
        print("  - history に複数の結果が入っている")
        print("  - used_depth < max_depth なら早期停止が効いている")
        
        return result
        
    except requests.exceptions.ConnectionError:
        print(f"❌ 接続エラー: {clarify_url} に接続できません")
        print("   Clarify Mini が起動しているか確認してください")
        return None
    except Exception as e:
        print(f"❌ エラー: {e}")
        return None


def main():
    """メインテスト実行"""
    print("\n" + "=" * 60)
    print("Auto Depth Loop 検証テスト")
    print("=" * 60 + "\n")
    
    # STEP1: 軽いタスク
    light_result = test_light_task()
    print("\n")
    
    # STEP2: 重いタスク
    heavy_result = test_heavy_task()
    print("\n")
    
    # STEP3: Clarify Mini 直接
    clarify_result = test_clarify_mini_direct()
    print("\n")
    
    # まとめ
    print("=" * 60)
    print("【検証結果まとめ】")
    print("=" * 60)
    
    if light_result:
        light_depth = light_result.get('used_depth', 'N/A')
        print(f"軽いタスク: used_depth = {light_depth}")
    
    if heavy_result:
        heavy_depth = heavy_result.get('used_depth', 'N/A')
        print(f"重いタスク: used_depth = {heavy_depth}")
        
        if light_result and heavy_result:
            light_depth = light_result.get('used_depth')
            heavy_depth = heavy_result.get('used_depth')
            if isinstance(light_depth, int) and isinstance(heavy_depth, int):
                if heavy_depth > light_depth:
                    print(f"✅ 深度の切り替えが確認できました ({light_depth} → {heavy_depth})")
                else:
                    print(f"⚠️  深度の差が小さいです ({light_depth} → {heavy_depth})")
    
    if clarify_result:
        clarify_depth = clarify_result.get('used_depth', 'N/A')
        max_depth = clarify_result.get('max_depth', 'N/A')
        print(f"Clarify Mini直接: used_depth = {clarify_depth} / max_depth = {max_depth}")
        if isinstance(clarify_depth, int) and isinstance(max_depth, int):
            if clarify_depth < max_depth:
                print(f"✅ 早期停止が効いています ({clarify_depth} < {max_depth})")
    
    print("\n" + "=" * 60)


if __name__ == "__main__":
    main()
